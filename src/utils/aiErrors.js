export const STAGES = { context: "Preparando o contexto", generating: "Gerando a análise", cache: "Recuperando análise salva" };

export const AI_ERRORS = {
  AUTH_REQUIRED: "Entre com sua conta do GitHub para usar a IA.",
  AI_QUOTA: "Você atingiu o limite diário de análises. Tente novamente amanhã.",
  AI_BUSY: "Você já tem uma análise em andamento. Aguarde ela terminar.",
  AI_OVERLOADED: "Muitas análises em andamento. Tente em instantes.",
  AI_TIMEOUT: "A IA demorou demais para responder. Tente novamente.",
  AI_RATE_LIMIT: "Limite de uso da IA atingido. Aguarde um pouco.",
  RATE_LIMITED: "Muitas requisições. Aguarde um instante.",
  NO_API_KEY: "A IA não está configurada neste servidor.",
  NETWORK: "Não foi possível falar com o servidor.",
};
export const aiErrorText = (e) => AI_ERRORS[e?.code] || e?.message || "A IA não conseguiu responder agora.";

