import { useEffect, useState } from "react";
import Icon from "./Icon";

const DISMISSED_KEY = "devdash:install-dismissed-at";
const COOLDOWN_MS = 14 * 24 * 60 * 60 * 1000;

function isStandalone() {
  if (typeof window === "undefined") return true;
  return (
    window.matchMedia?.("(display-mode: standalone)").matches ||
    window.navigator.standalone === true
  );
}

function isIos() {
  if (typeof window === "undefined") return false;
  const ua = window.navigator.userAgent || "";
  return /iphone|ipad|ipod/i.test(ua) || (ua.includes("Macintosh") && navigator.maxTouchPoints > 1);
}

function wasDismissed() {
  try {
    const at = Number(localStorage.getItem(DISMISSED_KEY));
    return Number.isFinite(at) && at > 0 && Date.now() - at < COOLDOWN_MS;
  } catch {
    return false;
  }
}

export default function InstallApp() {
  const [promptEvent, setPromptEvent] = useState(null);
  const [hidden, setHidden] = useState(() => isStandalone() || wasDismissed());
  const [installing, setInstalling] = useState(false);
  const ios = isIos();

  useEffect(() => {
    if (hidden) return undefined;
    const onPrompt = (event) => {
      event.preventDefault();
      setPromptEvent(event);
    };
    const onInstalled = () => setHidden(true);
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, [hidden]);

  if (hidden || (!promptEvent && !ios)) return null;

  const dismiss = () => {
    try {
      localStorage.setItem(DISMISSED_KEY, String(Date.now()));
    } catch {
      /* ignora */
    }
    setHidden(true);
  };

  const install = async () => {
    if (!promptEvent || installing) return;
    setInstalling(true);
    try {
      await promptEvent.prompt();
      const choice = await promptEvent.userChoice;
      if (choice?.outcome === "accepted") setHidden(true);
      else dismiss();
    } catch {
      dismiss();
    } finally {
      setInstalling(false);
      setPromptEvent(null);
    }
  };

  return (
    <section className="install-card" aria-label="Instalar aplicativo">
      <span className="install-icon" aria-hidden="true">
        <Icon name="install" size={20} />
      </span>
      <div className="install-copy">
        <strong>Instalar o Dev Dash</strong>
        <p>
          {ios && !promptEvent
            ? "No Safari, toque em Compartilhar e depois em Adicionar à Tela de Início."
            : "Acesso rápido pela tela inicial, em tela cheia e com atalhos."}
        </p>
        {promptEvent && (
          <button type="button" className="install-button" onClick={install} disabled={installing}>
            {installing ? "Abrindo instalação..." : "Instalar aplicativo"}
          </button>
        )}
      </div>
      <button type="button" className="install-dismiss" aria-label="Agora não" onClick={dismiss}>
        <Icon name="close" size={16} />
      </button>
    </section>
  );
}
