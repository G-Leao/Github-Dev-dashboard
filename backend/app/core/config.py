"""Configuração da aplicação, lida de variáveis de ambiente (ver .env.example)."""

from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://devdash:devdash@localhost:5432/devdash"

    # Onde o navegador acessa o front e a API (usado em CORS, redirects e CSRF).
    frontend_origin: str = "http://localhost:5173"
    api_public_url: str = "http://localhost:5173"
    cookie_domain: str | None = None
    session_ttl_days: int = 14
    trust_proxy: bool = False

    # GitHub: token de aplicação (opcional, eleva o limite) e OAuth App (botão "Entrar com GitHub", opcional).
    github_token: str | None = None
    github_client_id: str | None = None
    github_client_secret: str | None = None
    github_api_url: str = "https://api.github.com"
    github_timeout_seconds: float = 15.0
    github_max_repo_pages: int = 10

    # TTLs do cache do GitHub (segundos).
    ttl_profile: int = 900
    ttl_repos: int = 1800
    ttl_events: int = 300
    ttl_graphql: int = 21600
    ttl_repo_details: int = 21600
    sync_min_interval: int = 300
    # Entradas do cache em memória na frente do PostgreSQL (0 desliga a memória).
    cache_memory_max_entries: int = 256

    # IA
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"  # tier grátis com folga (~500 req/dia)
    gemini_fallback_model: str | None = None
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_max_output_tokens: int = 2048
    gemini_thinking_budget: int | None = None
    ai_first_token_timeout: float = 20.0
    ai_total_timeout: float = 60.0
    ai_max_concurrency: int = 8
    ai_daily_requests: int = 30
    ai_daily_tokens: int = 200_000
    ai_allow_anonymous: bool = False
    ai_max_question_chars: int = 500

    # Limites de uso (requisições por minuto, por usuário ou IP).
    rate_limit_read_per_minute: int = 120
    rate_limit_write_per_minute: int = 60
    rate_limit_ai_per_minute: int = 8

    # Jobs e retenção
    scheduler_enabled: bool = False
    sync_max_profiles: int = 50
    retention_events_days: int = 365
    retention_profile_idle_days: int = 90
    retention_ai_days: int = 90

    dev_login_enabled: bool | None = None
    # Retenção na inicialização: alternativa ao agendador para instâncias que dormem sem uso.
    retention_on_startup: bool = False

    @field_validator("database_url")
    @classmethod
    def _normalize_db_url(cls, v: str) -> str:
        """Aceita a URL como provedores (Neon, Render...) a entregam e converte para o driver asyncpg."""
        for prefix in ("postgresql://", "postgres://"):
            if v.startswith(prefix):
                v = "postgresql+asyncpg://" + v[len(prefix) :]
        parts = urlsplit(v)
        query = []
        for k, val in parse_qsl(parts.query):
            if k == "sslmode":  # asyncpg usa "ssl"
                k = "ssl"
            if k in ("channel_binding",):  # não suportado pelo asyncpg
                continue
            query.append((k, val))
        return urlunsplit(parts._replace(query=urlencode(query)))

    @model_validator(mode="after")
    def _defaults_and_checks(self) -> "Settings":
        if self.dev_login_enabled is None:
            self.dev_login_enabled = self.env == "development"
        if self.env == "production":
            if self.dev_login_enabled:
                raise ValueError("DEV_LOGIN_ENABLED não pode estar ativo em produção")
            if not self.frontend_origin.startswith("https://"):
                raise ValueError("FRONTEND_ORIGIN deve usar https em produção")
            if not self.api_public_url.startswith("https://"):
                raise ValueError("API_PUBLIC_URL deve usar https em produção")
        if not 1 <= self.session_ttl_days <= 90:
            raise ValueError("SESSION_TTL_DAYS deve ficar entre 1 e 90")
        return self

    @property
    def cookie_secure(self) -> bool:
        return self.env == "production"

    @property
    def oauth_enabled(self) -> bool:
        return bool(self.github_client_id and self.github_client_secret)


@lru_cache
def get_settings() -> Settings:
    return Settings()
