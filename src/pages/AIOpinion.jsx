import { useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import Answer from "../components/Answer";
import { AiMeta, AiProgress } from "../components/AiStatus";
import { aiErrorText } from "../utils/aiErrors";
import { LoginNeeded } from "../components/AuthMenu";
import { useAuth } from "../context/auth";
import useAiStream from "../hooks/useAiStream";
import useApi from "../hooks/useApi";
import { api } from "../services/api";

const storeKey = (login) => `devdash:ai:${login.toLowerCase()}`;
const load = (login) => {
  try {
    const v = JSON.parse(localStorage.getItem(storeKey(login)));
    return Array.isArray(v) ? v : [];
  } catch {
    return [];
  }
};
const save = (login, messages) => {
  try {
    localStorage.setItem(storeKey(login), JSON.stringify(messages.slice(-20)));
  } catch {
    /* sem armazenamento */
  }
};

export default function AIOpinion() {
  const { login } = useOutletContext();
  const { user, loading: authLoading } = useAuth();
  if (authLoading) return null;
  if (!user) return <LoginNeeded>O AI Reviewer exige uma conta do GitHub para limitar o uso diário.</LoginNeeded>;
  return <Chat key={login} login={login} />;
}

function Chat({ login }) {
  const [messages, setMessages] = useState(() => load(login));
  const [input, setInput] = useState("");
  const [last, setLast] = useState(null);
  const ai = useAiStream();
  const endRef = useRef(null);
  const presets = useApi(() => api.aiPresets(), []);
  const quota = useApi(() => api.aiQuota(), [ai.status === "done"]);
  const running = ai.status === "running";

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, ai.text, ai.status]);

  async function ask(text, kind = "chat") {
    const question = text.trim();
    if (!question || running) return;
    const history = messages.filter((m) => !m.error).slice(-6).map((m) => ({ role: m.role, content: m.text.slice(0, 4000) }));
    const next = [...messages, { role: "user", text: question }];
    setMessages(next);
    setInput("");
    setLast({ text, kind });
    const answer = await ai.run({ login, kind, question: kind === "chat" ? question : undefined, history });
    if (answer) {
      const done = [...next, { role: "assistant", text: answer }];
      setMessages(done);
      save(login, done);
    }
  }

  function clear() {
    ai.reset();
    setMessages([]);
    setLast(null);
    save(login, []);
  }

  return (
    <div className="stack">
      <section className="glass card terminal" aria-label="AI Opinion">
        <div className="term-bar">
          <span className="term-dots" aria-hidden="true"><i /> <i /> <i /></span>
          <span className="term-title">AI OPINION · <span className="term-username">@{login}</span></span>
          {quota.data && <span className="muted small">{quota.data.requests_used}/{quota.data.requests_limit} hoje</span>}
          {messages.length > 0 && <button className="btn ghost" type="button" onClick={clear}>Limpar</button>}
        </div>

        <div className="term-log" aria-live="polite">
          {messages.length === 0 && !running && (
            <p className="muted term-hint">Pergunte ao AI Reviewer sobre este perfil. Os números são calculados pelo sistema e a IA só os interpreta; ela não vê o código dos repositórios.</p>
          )}
          {messages.map((m, i) => m.role === "user" ? (
            <p key={i} className="term-user"><span aria-hidden="true">&gt;</span> {m.text}</p>
          ) : (
            <div key={i}><p className="term-label">AI Reviewer</p><Answer text={m.text} /></div>
          ))}
          {running && ai.text && <div><p className="term-label">AI Reviewer</p><Answer text={ai.text} /></div>}
          <AiProgress status={ai.status} stage={ai.stage} onCancel={ai.cancel} />
          {ai.status === "cancelled" && <p className="muted small">Análise cancelada.</p>}
          {ai.status === "done" && <AiMeta cached={ai.cached} truncated={ai.truncated} info={ai.info} />}
          {ai.status === "error" && (
            <p className="term-error" role="alert">
              <span aria-hidden="true">!</span>{aiErrorText(ai.error)}
              {last && ai.error?.code !== "AI_QUOTA" && <button className="btn ghost" onClick={() => { setMessages((m) => m.slice(0, -1)); ask(last.text, last.kind); }}>Tentar de novo</button>}
            </p>
          )}
          <div ref={endRef} />
        </div>

        <div className="term-presets">
          <button className="btn ghost" disabled={running} onClick={() => ask("Faça uma análise geral deste perfil.", "profile_overview")}>Análise geral</button>
          {(presets.data?.questions || []).slice(1).map((q) => (
            <button key={q} className="btn ghost" disabled={running} onClick={() => ask(q)}>{q}</button>
          ))}
        </div>

        <form className="term-input" onSubmit={(e) => { e.preventDefault(); ask(input); }}>
          <span aria-hidden="true">&gt;</span>
          <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Faça outra pergunta..."
            aria-label="Pergunta para o AI Reviewer" maxLength={500} disabled={running} />
          <button className="btn" type="submit" disabled={running || !input.trim()}>Enviar</button>
        </form>
      </section>
    </div>
  );
}
