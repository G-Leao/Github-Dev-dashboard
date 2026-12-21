import { Component } from "react";

export default class ErrorBoundary extends Component {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(error) {
    console.error("Falha de renderização:", error);
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="glass card empty" role="alert">
        <h2>Algo deu errado nesta tela</h2>
        <p className="muted">Recarregue a página. Se o problema continuar, volte à tela inicial.</p>
        <button className="btn" onClick={() => window.location.reload()}>Recarregar</button>
      </div>
    );
  }
}
