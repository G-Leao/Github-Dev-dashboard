import { describeError } from "../services/api";

export function StateMessage({ title, children, action }) {
  return (
    <div className="glass card empty" role="status">
      <h2>{title}</h2>
      {children && <p className="muted">{children}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry }) {
  const [title, text] = describeError(error);
  return (
    <div className="glass card empty" role="alert">
      <h2>{title}</h2>
      <p className="muted">{text}</p>
      {onRetry && <button className="btn" onClick={onRetry}>Tentar novamente</button>}
    </div>
  );
}
