"""Provedor Gemini com streaming (SSE), prazo total, prazo até o primeiro trecho e um retry.

Não há reescrita da resposta: se o modelo parar por limite de tokens, a resposta sai marcada como
truncada em vez de ser regenerada por inteiro.
"""

import asyncio
import json
import random
import time
from collections.abc import AsyncIterator
from urllib.parse import quote

import httpx

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger

log = get_logger(__name__)

TRANSIENT = {"AI_RATE_LIMIT", "AI_TEMPORARY_UNAVAILABLE", "AI_TIMEOUT"}
IDLE_TIMEOUT = 20.0


class AIError(AppError):
    def __init__(self, code: str, message: str, status: int = 502, retry_after: float | None = None):
        headers = {"Retry-After": str(max(1, int(retry_after)))} if retry_after else {}
        super().__init__(code, message, status, headers=headers)
        self.retry_after = retry_after


ERROR_MESSAGES = {
    "NO_API_KEY": ("Chave da IA não configurada no servidor.", 503),
    "AI_RATE_LIMIT": ("Limite de uso da IA atingido. Aguarde um pouco e tente de novo.", 429),
    "AI_AUTH": ("O Gemini recusou a chave ou a permissão da API.", 502),
    "AI_MODEL_UNAVAILABLE": ("O modelo Gemini configurado não está disponível.", 502),
    "AI_TEMPORARY_UNAVAILABLE": ("O Gemini está com alta demanda no momento. Tente novamente.", 503),
    "AI_UPSTREAM_UNAVAILABLE": ("Não foi possível obter uma resposta do Gemini.", 502),
    "AI_INVALID_RESPONSE": ("O Gemini retornou uma resposta inválida.", 502),
    "AI_RESPONSE_BLOCKED": ("O Gemini interrompeu esta resposta. Reformule a pergunta.", 502),
    "AI_TIMEOUT": ("A IA demorou demais para responder. Tente novamente.", 504),
}


def make_error(code: str, retry_after: float | None = None) -> AIError:
    message, status = ERROR_MESSAGES[code]
    return AIError(code, message, status, retry_after)


def _map_http_error(status: int, body: bytes, headers) -> AIError:
    try:
        err = json.loads(body).get("error", {})
    except ValueError:
        err = {}
    msg = str(err.get("message", ""))
    retry_after = None
    try:
        retry_after = float(headers.get("retry-after", ""))
    except ValueError:
        pass
    if status == 429 or err.get("status") == "RESOURCE_EXHAUSTED":
        return make_error("AI_RATE_LIMIT", retry_after)
    if status == 503 or err.get("status") == "UNAVAILABLE":
        return make_error("AI_TEMPORARY_UNAVAILABLE", retry_after)
    if status in (401, 403) or "api key" in msg.lower():
        return make_error("AI_AUTH")
    if status == 404:
        return make_error("AI_MODEL_UNAVAILABLE")
    log.error("gemini_upstream_error", extra={"status": status, "code": err.get("status", "unknown")})
    return make_error("AI_UPSTREAM_UNAVAILABLE")


class GeminiProvider:
    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None):
        self.s = settings
        self._http = http or httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=None))

    async def aclose(self) -> None:
        await self._http.aclose()

    def _payload(self, system: str, contents: list[dict]) -> dict:
        config: dict = {"maxOutputTokens": self.s.gemini_max_output_tokens}
        if self.s.gemini_thinking_budget is not None:
            config["thinkingConfig"] = {"thinkingBudget": self.s.gemini_thinking_budget}
        return {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": config}

    async def stream(self, system: str, contents: list[dict]) -> AsyncIterator[dict]:
        """Emite {"type": "delta", "text"} e, no fim, {"type": "end", ...métricas}."""
        if not self.s.gemini_api_key:
            raise make_error("NO_API_KEY")
        payload = self._payload(system, contents)
        start = time.monotonic()
        deadline = start + self.s.ai_total_timeout
        models = [self.s.gemini_model]
        if self.s.gemini_fallback_model:
            models.append(self.s.gemini_fallback_model)
        attempt = 0
        while True:
            model = models[min(attempt, len(models) - 1)]
            attempt += 1
            emitted = False
            try:
                async for event in self._attempt(model, payload, deadline):
                    if event["type"] == "delta":
                        emitted = True
                    else:
                        event.update(
                            attempts=attempt,
                            model=model,
                            first_token_ms=event.get("first_token_ms"),
                            latency_ms=round((time.monotonic() - start) * 1000),
                        )
                    yield event
                return
            except AIError as exc:
                retry = exc.code in TRANSIENT and not emitted and attempt < 2
                wait = min(exc.retry_after or random.uniform(0.5, 1.5), 5.0)
                if not retry or time.monotonic() + wait + 3 > deadline:
                    raise
                log.warning("gemini_retry", extra={"code": exc.code, "attempt": attempt, "model": model})
                await asyncio.sleep(wait)

    async def _attempt(self, model: str, payload: dict, deadline: float) -> AsyncIterator[dict]:
        url = f"{self.s.gemini_base_url.rstrip('/')}/models/{quote(model, safe='')}:streamGenerateContent"
        started = time.monotonic()
        first_token_ms = None
        finish = None
        usage: dict = {}
        got_text = False
        try:
            async with self._http.stream(
                "POST", url, params={"alt": "sse"}, json=payload, headers={"x-goog-api-key": self.s.gemini_api_key}
            ) as resp:
                if resp.status_code != 200:
                    raise _map_http_error(resp.status_code, await resp.aread(), resp.headers)
                lines = resp.aiter_lines().__aiter__()
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise make_error("AI_TIMEOUT")
                    limit = min(remaining, IDLE_TIMEOUT if got_text else self.s.ai_first_token_timeout)
                    try:
                        line = await asyncio.wait_for(anext(lines), limit)
                    except StopAsyncIteration:
                        break
                    except TimeoutError:
                        raise make_error("AI_TIMEOUT") from None
                    if not line.startswith("data:"):
                        continue
                    try:
                        data = json.loads(line[5:])
                    except ValueError:
                        raise make_error("AI_INVALID_RESPONSE") from None
                    if (data.get("promptFeedback") or {}).get("blockReason"):
                        raise make_error("AI_RESPONSE_BLOCKED")
                    usage = data.get("usageMetadata") or usage
                    cand = (data.get("candidates") or [{}])[0]
                    finish = cand.get("finishReason") or finish
                    for part in (cand.get("content") or {}).get("parts") or []:
                        text = part.get("text")
                        if isinstance(text, str) and text and not part.get("thought"):
                            if first_token_ms is None:
                                first_token_ms = round((time.monotonic() - started) * 1000)
                            got_text = True
                            yield {"type": "delta", "text": text}
        except httpx.HTTPError as exc:
            log.warning("gemini_network_error", extra={"error": type(exc).__name__})
            raise make_error("AI_TEMPORARY_UNAVAILABLE") from exc

        if not got_text:
            raise make_error(
                "AI_RESPONSE_BLOCKED" if finish in ("SAFETY", "RECITATION", "BLOCKLIST") else "AI_INVALID_RESPONSE"
            )
        yield {
            "type": "end",
            "finish_reason": finish,
            "truncated": finish == "MAX_TOKENS",
            "blocked": finish not in (None, "STOP", "MAX_TOKENS"),
            "first_token_ms": first_token_ms,
            "tokens_in": usage.get("promptTokenCount"),
            "tokens_out": usage.get("candidatesTokenCount"),
            "tokens_thinking": usage.get("thoughtsTokenCount"),
        }
