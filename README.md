<div align="center">

<img src="docs/screenshots/banner.svg" alt="GitHub Dev Dashboard" width="100%" />

**Transforme a atividade do GitHub em análise: evolução de perfil, saúde de repositórios, metas e revisão assistida por IA.**

React 19 · Vite 8 · Python · FastAPI · PostgreSQL · Gemini

**[Acessar a demo](https://github-dev-dashboard-one.vercel.app/)**

[Demonstração](#demonstração) · [Recursos](#recursos) · [Arquitetura](#arquitetura) · [Como rodar](#como-rodar) · [Deploy](#deploy) · [Limitações](#limitações)

</div>

---

## Demonstração

<img src="docs/screenshots/tour.gif" alt="Navegação pelo Overview, Repositórios e Analytics" width="100%" />

| Overview | Repositórios |
| :---: | :---: |
| <img src="docs/screenshots/overview.png" alt="Tela Overview" /> | <img src="docs/screenshots/repositories.png" alt="Tela de repositórios" /> |
| **Analytics** | **Saúde do repositório** |
| <img src="docs/screenshots/analytics.png" alt="Tela Analytics" /> | <img src="docs/screenshots/repository.png" alt="Detalhe e nota de saúde de um repositório" /> |

---

## Sobre

Em vez de apenas listar repositórios e números, o **GitHub Dev Dashboard** organiza dados de perfil, atividade e projetos para mostrar presença técnica, consistência e evolução ao longo do tempo.

O projeto começou como uma integração direta entre navegador e GitHub e evoluiu para uma arquitetura com API própria, banco de dados, autenticação e histórico.

> **O código calcula. A IA interpreta.**
> Métricas, pontuações e comparações são calculadas pela aplicação. A IA recebe esse contexto pronto e ajuda a interpretá-lo, sem substituir os cálculos.

## Recursos

| Área | O que faz |
| --- | --- |
| **Overview** | Dados do desenvolvedor, seguidores, estrelas e distribuição de linguagens |
| **Repositories** | Busca, filtro por linguagem, ordenação, forks opcionais e favoritos |
| **Analytics** | Consistência, sequências, semanas ativas, dias da semana e mapa de calor |
| **Evolution** | Histórico de estrelas, seguidores e repositórios a partir de snapshots |
| **Saúde do repositório** | Documentação, manutenção, práticas, stack, licença, testes e CI, com evidências |
| **Profile Review** | Avaliação da apresentação do perfil, com critérios e sugestões |
| **Comparação** | Perfis ou repositórios lado a lado, com apoio opcional da IA nos perfis |
| **Metas e XP** | Metas de commits, dias ativos, estrelas e repositórios, com conquistas e níveis |
| **Relatórios** | Janelas de 30 ou 90 dias, exportação em Markdown e narrativa opcional por IA |
| **AI Opinion** | Chat sobre um perfil ou repositório, com streaming, cancelamento e histórico no navegador |
| **Watchlist** | Acompanhamento de perfis de interesse |

> A nota de saúde mede **sinais estruturais observáveis**, não a qualidade do código-fonte.

## Conta e segurança

- Cadastro por e-mail e senha, com hash **Argon2**.
- Sessão em cookie `HttpOnly` com token opaco, armazenado como hash no banco.
- Login com GitHub opcional (escopo `read:user`); o token do GitHub não é armazenado.
- Favoritos, buscas, watchlist e preferências salvos na conta.
- Exportação e exclusão dos dados pessoais.
- Limite de tentativas e validação de origem em operações de escrita.

Visitantes podem usar as funcionalidades de leitura. Por padrão, a IA exige login.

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

- **Integração com o GitHub só no backend:** cache no PostgreSQL, requisições condicionais (ETag), paginação, *stale-if-error* e consolidação de chamadas simultâneas.
- **IA desacoplada:** o Gemini fica atrás de uma interface de provedor, com cache, controle de uso, limite de concorrência e respostas via Server-Sent Events.
- **Segredos no servidor:** nenhuma chave chega ao frontend.
- **Camadas separadas:** `api/v1` (endpoints), `services` (regras e cálculos), `models` (SQLAlchemy) e `core` (configuração, segurança e logs).

Mais detalhes: [Arquitetura completa](docs/ARCHITECTURE.md) · [ADR 0001: FastAPI e PostgreSQL](docs/adr/0001-backend-fastapi-postgres.md)

## Tecnologias

| Camada | Stack |
| --- | --- |
| Frontend | React 19, React Router 7, Recharts, CSS próprio com design tokens |
| Backend | Python 3.12+, FastAPI, Pydantic, HTTPX |
| Dados | PostgreSQL 16, SQLAlchemy 2 assíncrono, asyncpg, Alembic |
| IA | Google Gemini, SSE |
| Qualidade | Vitest, Testing Library, ESLint, pytest, respx, Ruff, pip-audit, npm audit |
| CI/Deploy | GitHub Actions, Vercel |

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

Edite `backend/.env`:

```env
ENV=development
FRONTEND_ORIGIN=http://localhost:5173
API_PUBLIC_URL=http://localhost:5173
DATABASE_URL=postgresql://devdash:devdash@localhost:5432/devdash
GEMINI_API_KEY=
GITHUB_TOKEN=
```

> ⚠️ Nunca coloque segredos em variáveis `VITE_` ou no código do frontend.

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

### Integrações

| Variável | Para que serve |
| --- | --- |
| `GITHUB_TOKEN` | Opcional. Aumenta o limite de requisições e habilita calendário de contribuições e linguagens por bytes |
| `GEMINI_API_KEY` | Necessária para os recursos de IA |
| `GEMINI_MODEL` / `GEMINI_FALLBACK_MODEL` | Modelo principal e alternativo |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | Login com GitHub (OAuth App) |

Callback do OAuth em desenvolvimento: `http://localhost:5173/api/v1/auth/github/callback`

## Scripts

| Onde | Comando | Descrição |
| --- | --- | --- |
| Raiz | `npm run dev` | Servidor de desenvolvimento |
| Raiz | `npm run build` / `npm run preview` | Build de produção e prévia |
| Raiz | `npm run build:check` | Orçamento de tamanho dos bundles |
| Raiz | `npm run lint` | ESLint |
| Raiz | `npm test` / `npm run test:watch` | Testes do frontend |
| Raiz | `npm run api` | Inicia a API local |
| Raiz | `npm run db:migrate` | Aplica as migrações |
| Raiz | `npm run api:test` | Testes do backend |
| `backend/` | `pytest -q` | Testes do backend |
| `backend/` | `ruff check app tests` | Lint |
| `backend/` | `ruff format --check app tests` | Formatação |

Os testes do backend usam um banco separado (`TEST_DATABASE_URL`).

## Qualidade

Há testes automatizados para autenticação, endpoints, analytics, saúde de repositórios, metas, IA, scheduler e componentes do frontend. A CI (`.github/workflows/ci.yml`) roda testes, lint, build e auditoria de dependências.

Parte da suíte simula as integrações externas, portanto não substitui uma validação ponta a ponta com os serviços reais.

## Estrutura

```text
├── backend/
│   ├── app/            # api/v1, core, db, models, services
│   ├── migrations/     # Alembic
│   └── tests/
├── src/                # components, context, hooks, pages, services, styles, utils, __tests__
├── docs/               # Arquitetura, deploy e ADRs
├── public/
├── scripts/
└── .github/workflows/
```

## Deploy

| Componente | Opções |
| --- | --- |
| Frontend | Vercel |
| API | Render, Railway, Fly.io ou VPS |
| Banco | PostgreSQL gerenciado (ex.: Neon) |

Antes de publicar:

1. Em `vercel.json`, troque o endereço de exemplo da API pelo endereço real.
2. Configure as variáveis de ambiente no host, com `ENV=production`.
3. Ajuste `FRONTEND_ORIGIN` e `API_PUBLIC_URL` para os endereços públicos.
4. Rode `alembic upgrade head` no deploy e configure o comando de inicialização.
5. Use `SCHEDULER_ENABLED=true` em apenas uma instância.

Passo a passo em [docs/DEPLOY.md](docs/DEPLOY.md).

## Limitações

- O GitHub expõe cerca de 90 dias e até 300 eventos públicos.
- O histórico de evolução começa no primeiro snapshot salvo pelo dashboard.
- Calendário de contribuições e linguagens por bytes dependem de `GITHUB_TOKEN`.
- A IA recebe metadados e indicadores; na revisão de repositório, não lê o código-fonte.
- As notas são heurísticas, não certificações de qualidade.
- O rate limit em memória atende uma única instância da API.

## Roadmap

- [ ] Recuperação de senha e confirmação de e-mail
- [ ] Rate limiting compartilhado entre instâncias
- [ ] Testes ponta a ponta com GitHub e Gemini reais
- [ ] Ampliação do histórico de snapshots

## Licença

Este repositório ainda não define uma licença open source.

---

<div align="center">

Desenvolvido por [Gustavo Leão](https://github.com/G-Leao) · [LinkedIn](https://linkedin.com/in/Gustavo-leaodev) · [Portfólio](https://gustavol.vercel.app)

</div>
