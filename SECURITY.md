# Segurança

O GitHub Dev Dashboard é um projeto pessoal gratuito, sem cobrança, assinatura
ou publicidade. Este documento explica como reportar um problema de segurança
e quais práticas o código adota hoje. Ele não afirma auditoria externa nem
conformidade total com a LGPD.

## Como reportar

Envie um e-mail para Dev.g.leao@gmail.com descrevendo o problema, os passos
para reproduzir e o impacto observado. Não inclua senhas, tokens ou dados de
terceiros na mensagem. Peço que o problema não seja divulgado publicamente
antes de uma correção ou de uma resposta minha pelo mesmo canal.

## Escopo

- Frontend publicado na Vercel e API FastAPI publicada no Render.
- Cadastro e login por e-mail e senha, login opcional com GitHub, sessões,
  favoritos, buscas, acompanhamento, metas, preferências e análises de IA.
- Fora do escopo: os serviços de terceiros usados (GitHub, Google Gemini,
  Vercel, Render e Neon), que têm canais próprios de reporte.

## Práticas adotadas

- Senhas somente como hash Argon2; sessões opacas guardadas como hash no
  banco, em cookie HttpOnly, SameSite Lax e Secure em produção.
- Token OAuth do GitHub usado só no retorno do login e nunca armazenado;
  chaves de IA e do GitHub somente no servidor.
- Proteção CSRF por origem nas operações de escrita, incluindo cadastro e
  login; CORS restrito à origem do frontend.
- Limites de requisições por usuário ou IP, limite diário de IA por conta e
  teto de tamanho do corpo das requisições.
- Consultas parametrizadas via SQLAlchemy; dados pessoais sempre filtrados
  pelo usuário autenticado.
- Cabeçalhos de segurança no frontend (CSP, HSTS, X-Frame-Options,
  Referrer-Policy, Permissions-Policy) e na API, com `Cache-Control:
  no-store` nas respostas de autenticação, conta e IA.
- Exportação completa dos dados da conta em JSON e exclusão de conta com
  confirmação no servidor e senha atual quando a conta tem senha, apagando
  também as análises de IA da conta.
- Retenção configurada para eventos, buscas, análises de IA, sessões
  expiradas, cache e perfis públicos ociosos, executada pelo agendador ou na
  inicialização da API conforme a configuração da instância.
- CI com testes de frontend e backend, lint, build e auditoria de
  dependências (`npm audit` e `pip-audit`); atualizações semanais sugeridas
  pelo Dependabot.

## Limites conhecidos

- Backups dependem do plano do banco gerenciado; não há backup próprio
  automatizado nem restauração em prazo garantido.
- Não há monitoramento ou alerta próprio além dos painéis dos provedores e
  dos endpoints de saúde da API.
- Dados públicos do GitHub em cache e snapshots seguem a retenção própria e
  não são apagados pela exclusão de uma conta do Dev Dash.
- O cadastro informa quando um e-mail já tem conta, por decisão de
  usabilidade; o login, por outro lado, responde de forma genérica.
