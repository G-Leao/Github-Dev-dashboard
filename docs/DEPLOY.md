# Deploy

O front continua no Vercel; a API roda em qualquer host Python (Render, Railway, Fly.io, VPS) com PostgreSQL 16 ou Neon.

## 1. Banco
Crie um PostgreSQL e use a URL no formato `postgresql+asyncpg://usuario:senha@host:5432/banco`.

## 2. API
No Render, o caminho mais curto é o **Blueprint** versionado na raiz (`render.yaml`): New → Blueprint → este repositório. Ele cria o serviço `github-dev-dashboard-api` no plano gratuito, com root `backend`, health check em `/api/v1/health` e as variáveis não secretas já preenchidas; faltam só `DATABASE_URL`, `GEMINI_API_KEY` e `GITHUB_TOKEN` no painel.

Manual (Render, Railway, Fly.io ou um VPS, sem Docker):

- **Build:** `pip install -r requirements.txt` (diretório raiz do serviço: `backend`)
- **Start:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers`

Variáveis obrigatórias em produção:

| Variável | Observação |
|---|---|
| `ENV=production` | Desliga o login de desenvolvimento e a documentação `/docs`; o cookie de sessão passa a `Secure` |
| `DATABASE_URL` | A connection string do provedor (`postgresql://...` serve; o prefixo é ajustado sozinho) |
| `FRONTEND_ORIGIN` / `API_PUBLIC_URL` | URL pública do front (a mesma que o usuário vê) |
| `GEMINI_API_KEY` | Somente no servidor |
| `GITHUB_TOKEN` | Recomendado: 5.000 req/h e calendário de contribuições |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | Opcional: botão "Entrar com GitHub". Callback `https://SEU-FRONT/api/v1/auth/github/callback` |
| `SCHEDULER_ENABLED=false` | No plano gratuito o serviço dorme e os jobs não são confiáveis; ligue (`true`) só com instância sempre ativa, em **uma** instância apenas |
| `RETENTION_ON_STARTUP=true` | Sem agendador, roda a rotina de retenção ao acordar a API (o Blueprint já traz ligado); com `SCHEDULER_ENABLED=true` ela é ignorada |
| `TRUST_PROXY=true` | Atrás de proxy, para o limite de uso enxergar o IP real |

A aplicação recusa iniciar em produção com `DEV_LOGIN_ENABLED=true`. O padrão é `gemini-3.5-flash-lite`, o modelo com folga no tier gratuito do Gemini; confira o nome em `GEMINI_MODEL` na documentação do Google — um modelo inexistente aparece como `AI_MODEL_UNAVAILABLE`.

## 3. Front (Vercel)
O `vercel.json` já traz o rewrite de `/api/:path*` para `https://github-dev-dashboard-api.onrender.com/api/:path*` (antes da regra do SPA); se publicar a API em outro endereço, troque o destino. Assim front e API ficam na mesma origem para os cookies de sessão. O front não precisa de variáveis de ambiente.

## 4. Verificação
`GET /api/v1/health` (processo), `GET /api/v1/ready` (banco) e `GET /api/v1/rate-limit` (cota do GitHub).
