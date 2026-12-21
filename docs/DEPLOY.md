# Deploy

O front continua no Vercel; a API roda em qualquer host Python (Render, Railway, Fly.io, VPS) com PostgreSQL 16 ou Neon.

## 1. Banco
Crie um PostgreSQL e use a URL no formato `postgresql+asyncpg://usuario:senha@host:5432/banco`.

## 2. API
Em Render, Railway, Fly.io ou um VPS, sem Docker:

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
| `SCHEDULER_ENABLED=true` | Em **uma** instância apenas |
| `TRUST_PROXY=true` | Atrás de proxy, para o limite de uso enxergar o IP real |

A aplicação recusa iniciar em produção com `DEV_LOGIN_ENABLED=true`. Confira o nome do modelo em `GEMINI_MODEL` na documentação do Google; um modelo inexistente aparece como `AI_MODEL_UNAVAILABLE`.

## 3. Front (Vercel)
Edite `vercel.json` trocando `SUA-API.example.com` pelo host da API. O front não precisa de variáveis de ambiente.

## 4. Verificação
`GET /api/v1/health` (processo), `GET /api/v1/ready` (banco) e `GET /api/v1/rate-limit` (cota do GitHub).
