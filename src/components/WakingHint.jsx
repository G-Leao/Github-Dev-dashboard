import { useEffect, useState } from "react";

/**
 * Aviso de espera longa (cold start): o servidor gratuito dorme sem uso e a
 * primeira requisição pode levar até ~1 minuto enquanto ele acorda. Só
 * aparece se o carregamento passar do limite, para não poluir cargas rápidas.
 */
export default function WakingHint({ delayMs = 4000 }) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), delayMs);
    return () => clearTimeout(timer);
  }, [delayMs]);
  if (!slow) return null;
  return (
    <p className="notice waking-hint" role="status">
      Ainda carregando — na primeira visita o servidor gratuito pode levar até cerca de um minuto para acordar.
      Não precisa recarregar a página.
    </p>
  );
}
