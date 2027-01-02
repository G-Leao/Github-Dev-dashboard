<div align="center">

<img src="docs/screenshots/banner.svg" alt="GitHub Dev Dashboard" width="100%" />

**Transforme a atividade do GitHub em análise: evolução de perfil, saúde de repositórios, metas e revisão assistida por IA.**

React 19 · Vite 8 · Python · FastAPI · PostgreSQL · Gemini

**[Acessar a demo](https://github-dev-dashboard-one.vercel.app/)** *(ver nota de status abaixo)*

[Demonstração](#demonstração) · [Recursos](#recursos) · [Arquitetura](#arquitetura) · [Como rodar](#como-rodar) · [Deploy](#deploy) · [Status e limitações](#status-e-limitações)

</div>

---

> **Status honesto (dezembro de 2026):** o projeto está em desenvolvimento ativo e a demo funciona completa: o frontend na Vercel chama a API publicada no Render (`github-dev-dashboard-api.onrender.com`) por um rewrite de `/api/*` na mesma origem, com banco no Neon. No plano gratuito a API dorme sem uso, então o primeiro acesso pode demorar cerca de um minuto para acordar (ver [Deploy](#deploy)).

## Demonstração

<img src="docs/screenshots/tour.gif" alt="Navegação pelo Overview, Repositórios e Analytics" width="100%" />

| Overview | Repositórios |
| :---: | :---: |
| <img src="docs/screenshots/overview.png" alt="Tela Overview" /> | <img src="docs/screenshots/repositories.png" alt="Tela de repositórios" /> |
| **Analytics** | **Saúde do repositório** |
| <img src="docs/screenshots/analytics.png" alt="Tela Analytics" /> | <img src="docs/screenshots/repository.png" alt="Detalhe e nota de saúde de um repositório" /> |

## Sobre

Em vez de apenas listar repositórios e números, o **GitHub Dev Dashboard** organiza dados de perfil, atividade e projetos para mostrar presença técnica, consistência e evolução ao longo do tempo.

O projeto começou como uma integração direta entre navegador e GitHub e evoluiu para uma arquitetura com API própria, banco de dados, autenticação e histórico.

> **O código calcula. A IA interpreta.**
> Métricas, pontuações e comparações são calculadas pela aplicação. A IA recebe esse contexto pronto e ajuda a interpretá-lo, sem substituir os cálculos.

## Recursos

Páginas reais da aplicação (rotas em `src/App.jsx`):

| Área | Rota | O que faz |
| --- | --- | --- |
| **Overview** | `/u/:login` | Dados do desenvolvedor, seguidores, estrelas e distribuição de linguagens |
| **Repositories** | `/u/:login/repos` | Busca, filtro por linguagem, ordenação, forks opcionais e favoritos |
| **Analytics** | `/u/:login/analytics` | Consistência, sequências, semanas ativas, dias da semana e mapa de calor |
| **Evolution** | `/u/:login/evolution` | Histórico de estrelas, seguidores e repositórios a partir de snapshots |
| **Profile Review** | `/u/:login/review` | Avaliação da apresentação do perfil, com critérios e sugestões |
| **AI Opinion** | `/u/:login/ai` | Chat sobre um perfil ou repositório, com streaming, cancelamento e histórico no navegador |
| **Relatórios** | `/u/:login/reports` | Janelas de 30 ou 90 dias, exportação em Markdown e narrativa opcional por IA |
| **Saúde do repositório** | `/repo/:owner/:name` | Documentação, manutenção, práticas, stack, licença, testes e CI, com evidências |
| **Metas e XP** | `/goals` | Metas de commits, dias ativos, estrelas e repositórios, com conquistas e níveis |
| **Comparação** | `/compare?a=usuario&b=outro` | Perfis ou repositórios lado a lado em paralelo (avatar, linguagens, destaques; um lado inválido não apaga o outro), URL compartilhável, botão de inverter os lados, opinião opcional da IA nos perfis, resumo dos números sem IA quando ela está indisponível e exportação da comparação em Markdown |
| **Favoritos** | `/favorites` | Repositórios favoritados, salvos na conta |
| **Watchlist** | `/watchlist` | Acompanhamento de perfis de interesse |
| **Configurações** | `/settings` | Preferências da conta, incluindo o perfil padrão exibido ao abrir o app |
| **Privacidade** | `/privacidade` | Política de Privacidade pública, sem login |
| **Termos** | `/termos` | Termos de Uso públicos, sem login |

> A nota de saúde mede **sinais estruturais observáveis**, não a qualidade do código-fonte.

## Conta e segurança

- Cadastro por e-mail e senha, com hash **Argon2**.
- Sessão em cookie `HttpOnly` com token opaco, armazenado como hash no banco.
- Login com GitHub opcional (escopo `read:user`); o token do GitHub não é armazenado.
- Favoritos, buscas, watchlist e preferências salvos na conta.
- Exportação e exclusão dos dados pessoais.
- Limite de tentativas e validação de origem em operações de escrita, incluindo cadastro e login.
- Exclusão de conta com confirmação no servidor e senha atual quando a conta tem senha; exportação completa em JSON (favoritos, buscas, acompanhamento, metas, preferências, uso e análises de IA).
- Respostas de autenticação, conta e IA com `Cache-Control: no-store` e teto de tamanho do corpo das requisições.
- Headers de segurança no frontend (`vercel.json`: CSP, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`) e na API (incluindo HSTS em produção).

Visitantes podem usar as funcionalidades de leitura. Por padrão, a IA exige login (`AI_ALLOW_ANONYMOUS=false`).

## Privacidade e termos

Publiquei a [Política de Privacidade](https://github-dev-dashboard-one.vercel.app/privacidade) e os [Termos de Uso](https://github-dev-dashboard-one.vercel.app/termos) como páginas públicas do Dev Dash, acessíveis sem login pelas rotas `/privacidade` e `/termos`.

Em resumo honesto: a conta é opcional, a senha fica somente como hash Argon2, o token OAuth do GitHub não é armazenado, dados públicos do GitHub ficam em cache e snapshots para histórico e evolução, e a IA com Gemini só recebe contexto quando um recurso de IA é acionado. Na tela Conta dá para exportar os dados em JSON, excluir a conta e registrar o aceite da versão vigente dos textos. O cadastro novo por e-mail exige esse aceite, com data e versão gravados no banco. Contas antigas e o login com GitHub seguem funcionando e podem registrar o aceite depois na tela Conta.

A exclusão da conta remove os dados ligados ao usuário em cascata, incluindo as análises de IA da conta com pergunta e resultado. Dados públicos de perfil em cache e snapshots seguem a retenção própria. Os prazos, operadores, cookies, direitos do titular e limites estão descritos nas páginas legais. Não afirmo auditoria externa nem conformidade total com a LGPD. Contato de privacidade: Dev.g.leao@gmail.com.

## Arquitetura

```mermaid
flowchart TB
    U["Usuário"]
    FE["Frontend<br/>React 19 + Vite 8"]
    API["Backend<br/>FastAPI"]
    DB[("PostgreSQL")]
    GH["GitHub API<br/>REST + GraphQL"]
    AI["Gemini API"]
    JOB["APScheduler<br/>Snapshots e retenção"]

    U --> FE
    FE -->|"/api/v1 + cookie"| API
    API <--> DB
    API -->|"Cache e ETag"| GH
    API -->|"Contexto estruturado"| AI
    JOB --> API
```

**Destaques de engenharia**

- **Integração com o GitHub só no backend:** cache em memória e no PostgreSQL, requisições condicionais (ETag), paginação, *stale-if-error* e consolidação de chamadas simultâneas.
- **IA desacoplada:** o Gemini fica atrás de uma interface de provedor (`backend/app/services/gemini.py` / `ai_service.py`), com cache, controle de uso diário, limite de concorrência e respostas via Server-Sent Events.
- **Segredos no servidor:** nenhuma chave chega ao frontend; em desenvolvimento o Vite faz proxy de `/api` para o backend (`vite.config.js`), mantendo a mesma origem para os cookies de sessão.
- **Camadas separadas:** `api/v1` (endpoints), `services` (regras e cálculos), `models` (SQLAlchemy), `schemas`, `db` e `core` (configuração, segurança, rate limit e logs).

Mais detalhes: [Arquitetura completa](docs/ARCHITECTURE.md) · [Deploy](docs/DEPLOY.md) · [ADR 0001: FastAPI e PostgreSQL](docs/adr/0001-backend-fastapi-postgres.md)

## Tecnologias

| Camada | Stack |
| --- | --- |
| Frontend | React 19, React Router 7, Recharts 3, CSS próprio com design tokens, Vite 8 |
| Backend | Python 3.12+, FastAPI, Pydantic, HTTPX, Uvicorn |
| Dados | PostgreSQL 16, SQLAlchemy 2 assíncrono, asyncpg, Alembic |
| IA | Google Gemini (via API REST do backend), SSE |
| Qualidade | Vitest, Testing Library, ESLint, pytest, respx, Ruff, pip-audit, npm audit |
| CI/Deploy | GitHub Actions (`.github/workflows/ci.yml`), Vercel (frontend), Render (API), Neon (banco) |

## Como rodar

**Requisitos:** Node.js 20.19+ ou 22.12+, Python 3.12+ e PostgreSQL (16 recomendado, local ou gerenciado, como o Neon). Docker não é necessário.

### 1. Clone o projeto

```bash
git clone https://github.com/G-Leao/Github-Dev-dashboard.git
cd Github-Dev-dashboard
```

### 2. Crie o banco

```sql
CREATE USER devdash WITH PASSWORD 'devdash';
CREATE DATABASE devdash OWNER devdash;
```

> Credenciais apenas para desenvolvimento local.

### 3. Configure o backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Edite `backend/.env` a partir de `backend/.env.example`. Variáveis (somente os nomes; preencha com os seus valores):

| Variável | Obrigatória? | Para que serve |
| --- | --- | --- |
| `ENV` | Sim | `development`, `test` ou `production` |
| `DATABASE_URL` | Sim | Conexão com o PostgreSQL (local ou Neon) |
| `FRONTEND_ORIGIN` | Sim | Origem do frontend (CORS/cookies) |
| `API_PUBLIC_URL` | Sim | URL pública da API (callback do OAuth) |
| `GEMINI_API_KEY` | Para IA | Chave do Google Gemini, somente no servidor |
| `GEMINI_MODEL` / `GEMINI_FALLBACK_MODEL` | Não | Modelo principal e alternativo |
| `AI_DAILY_REQUESTS` | Não | Limite diário de requisições de IA por usuário |
| `AI_ALLOW_ANONYMOUS` | Não | Se visitantes sem login podem usar a IA (padrão: não) |
| `GITHUB_TOKEN` | Não | Aumenta o limite da API do GitHub e habilita calendário de contribuições e linguagens por bytes |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | Não | Login com GitHub (OAuth App) |
| `DEV_LOGIN_ENABLED` | Não | Login de teste sem senha, só em desenvolvimento; a aplicação recusa iniciar em produção com isso ligado |
| `SCHEDULER_ENABLED` | Não | Liga os snapshots/retenção agendados (APScheduler); use em apenas uma instância |

> ⚠️ Nunca coloque segredos em variáveis `VITE_` ou no código do frontend. A única variável de frontend prevista é `VITE_API_PROXY` (opcional, alvo do proxy de `/api` em desenvolvimento; padrão `http://localhost:8000`).

Callback do OAuth em desenvolvimento: `http://localhost:5173/api/v1/auth/github/callback`

### 4. Aplique as migrações e inicie a API

```bash
alembic upgrade head
python -m uvicorn app.main:app --reload
```

API em `http://localhost:8000` e documentação em `http://localhost:8000/docs` (desabilitada em produção).

### 5. Inicie o frontend

Em outro terminal, na raiz do projeto:

```bash
npm install
npm run dev
```

Acesse **http://localhost:5173** e crie uma conta em **Entrar → Criar uma conta**.

## Scripts

Scripts reais do `package.json` da raiz:

| Comando | Descrição |
| --- | --- |
| `npm run dev` | Servidor de desenvolvimento do frontend (Vite) |
| `npm run build` / `npm run preview` | Build de produção e prévia |
| `npm run build:check` | Orçamento de tamanho dos bundles (`scripts/check-bundle.mjs`) |
| `npm run lint` | ESLint |
| `npm test` / `npm run test:watch` | Testes do frontend (Vitest) |
| `npm run api` | Inicia a API local (`cd backend && python -m uvicorn app.main:app --reload`) |
| `npm run db:migrate` | Aplica as migrações (`cd backend && python -m alembic upgrade head`) |
| `npm run api:test` | Testes do backend (`cd backend && python -m pytest -q`) |

Em `backend/`: `pytest -q` (testes), `ruff check app tests` (lint) e `ruff format --check app tests` (formatação). Os testes do backend usam um banco separado (`TEST_DATABASE_URL`).

## Qualidade e CI

Há testes automatizados para autenticação/contas, endpoints, analytics, saúde de repositórios, metas, IA e scheduler (`backend/tests/`), além de componentes e utilitários do frontend (`src/__tests__/`).

A CI (`.github/workflows/ci.yml`) roda em push na `main` e em pull requests, com dois jobs:

- **frontend:** `npm ci`, lint, testes, build, `build:check` e `npm audit --audit-level=high` (Node 22).
- **backend:** PostgreSQL 16 como serviço, `ruff check`, `ruff format --check`, `pytest -q` e `pip-audit` (Python 3.13).

> **Estado atual (26/12/2026):** a CI está verde, as execuções recentes na `main` e nos PRs das Fases 1 a 3 do [plano de evolução](docs/PLANO.md) passaram nos dois jobs, e a API publicada no Render responde ao health check (`/api/v1/health`). Parte da suíte simula as integrações externas, portanto ela não substitui uma validação ponta a ponta com os serviços reais.

## Estrutura

```text
├── backend/
│   ├── app/            # api/v1, core, db, models, schemas, services
│   ├── migrations/     # Alembic
│   ├── tests/
│   ├── .env.example
│   ├── pyproject.toml
│   └── requirements.txt
├── src/                # components, context, hooks, pages, services, styles, utils, __tests__
├── docs/               # ARCHITECTURE.md, DEPLOY.md, ATUALIZACAO.md, adr/, screenshots/
├── public/
├── scripts/            # check-bundle.mjs
├── .github/workflows/  # ci.yml
├── vercel.json
└── vite.config.js
```

## Deploy

| Componente | Opções |
| --- | --- |
| Frontend | Vercel |
| API | Render, Railway, Fly.io ou VPS |
| Banco | PostgreSQL gerenciado (ex.: Neon) |

Antes de publicar:

1. Publique a API e, em `vercel.json`, aponte o rewrite de `/api/:path*` para o endereço real dela (hoje: `https://github-dev-dashboard-api.onrender.com/api/:path*`). Isso é necessário porque a CSP do frontend usa `connect-src 'self'`: o navegador só aceita chamadas para a mesma origem, então a API precisa ser acessada via proxy na mesma origem (o rewrite), apontar o frontend direto para outro domínio seria bloqueado pela CSP.
2. Configure as variáveis de ambiente no host, com `ENV=production`.
3. Ajuste `FRONTEND_ORIGIN` e `API_PUBLIC_URL` para os endereços públicos.
4. Rode `alembic upgrade head` no deploy e configure o comando de inicialização.
5. Use `SCHEDULER_ENABLED=true` em apenas uma instância.

Passo a passo em [docs/DEPLOY.md](docs/DEPLOY.md).

## Status e limitações

- Em desenvolvimento ativo; a demo pública usa a API no plano gratuito do Render, que dorme sem uso, o primeiro acesso pode demorar cerca de um minuto.
- O GitHub expõe cerca de 90 dias e até 300 eventos públicos.
- O histórico de evolução começa no primeiro snapshot salvo pelo dashboard.
- Calendário de contribuições e linguagens por bytes dependem de `GITHUB_TOKEN`.
- A IA recebe metadados e indicadores; na revisão de repositório, não lê o código-fonte.
- As notas são heurísticas, não certificações de qualidade.
- O rate limit em memória atende uma única instância da API.

## Roadmap

- [x] Confirmar execução verde da CI
- [x] Publicar a API e apontar a demo para ela (rewrite de `/api/*` no `vercel.json`)
- [x] Cache em memória, comparação completa, resumo sem IA e exportação da comparação em Markdown (Fases 1 a 4 de [docs/PLANO.md](docs/PLANO.md))
- [ ] Recuperação de senha e confirmação de e-mail
- [ ] Rate limiting compartilhado entre instâncias
- [ ] Testes ponta a ponta com GitHub e Gemini reais
- [ ] Ampliação do histórico de snapshots

## Licença

Licença MIT, veja [LICENSE](LICENSE).

---

<div align="center">

Desenvolvido por [Gustavo Leão](https://github.com/G-Leao) · [LinkedIn](https://linkedin.com/in/Gustavo-leaodev) · [Portfólio](https://gustavol.vercel.app)

</div>
