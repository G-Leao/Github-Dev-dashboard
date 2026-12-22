<div align="center">

# GitHub Dev Dashboard

**Análise de perfis e repositórios do GitHub com histórico, nota de saúde e um revisor assistido por IA.**

React · Vite · FastAPI · PostgreSQL · Gemini

[Funcionalidades](#funcionalidades) · [Arquitetura](#arquitetura) · [Como executar](#como-executar-sem-docker) · [Estado de verificação](#estado-de-verificação)

</div>

---

## Sobre o projeto

O Dev Dash transforma dados públicos do GitHub em uma interface de análise: visão geral do desenvolvedor, exploração de repositórios, indicadores de atividade, evolução ao longo do tempo e uma conversa com um revisor de IA.

Começou como um exercício de integração entre React e a API do GitHub, chamada direto do navegador. Hoje há um backend próprio em Python (FastAPI + PostgreSQL) que consulta o GitHub com cache, guarda snapshots diários, autentica o usuário e é o único a falar com o Gemini. A decisão está registrada em [docs/adr/0001](docs/adr/0001-backend-fastapi-postgres.md).

O princípio da IA: **o código calcula, o modelo interpreta**. Números, notas e comparações vêm de Python; o modelo só os interpreta, e as instruções o proíbem de inventar o que os dados não mostram.

A interface mantém o tema escuro com painéis translúcidos (azul para marca, ciano para dados, verde para semântica de atividade).

## Screenshots

> Ainda não há capturas de tela de dados reais no repositório. Rode o projeto, salve imagens em `docs/screenshots/` e substitua este bloco.

## Funcionalidades

### Perfil
- **Overview:** cartão do perfil, repositórios, seguidores, estrelas (forks excluídos por padrão, e isso aparece na tela), repositórios criados por ano, linguagens (por bytes de código quando há token no servidor; senão por repositório, com a base indicada) e frameworks/ferramentas detectados.
- **Repos:** busca, filtro por linguagem, ordenação, opção de incluir forks, favoritos. Cada card abre o detalhe do repositório.
- **Analytics:** commits por projeto e janela real dos eventos, consistência (sequências e semanas ativas), distribuição por dia da semana, mapa de calor navegável por teclado com alternativa em tabela e, com token no servidor, o calendário de contribuições de um ano.
- **Evolução:** estrelas, seguidores e repositórios a partir de snapshots diários, com marcos. A tela informa a data do primeiro snapshot; não há dados anteriores a ele.
- **Revisão do perfil:** nota de 0 a 100 por critérios de apresentação (bio, README de perfil, descrições, tópicos, demos, atividade), com evidência e próximos passos.
- **Relatórios:** resumo de 30 ou 90 dias com números calculados, variação entre snapshots, download em Markdown e narrativa opcional por IA.
- **AI Opinion:** conversa em streaming, com cancelamento, nova tentativa, conversa persistida no navegador, indicação de resposta salva e de resposta cortada.

### Metas e conquistas
Contas logadas definem metas como "20 commits por semana" ou "10 estrelas" (commits, contribuições, dias ativos, sequência, estrelas, repositórios e repositórios bem documentados). O progresso é recalculado a partir dos dados salvos, sem contagem manual: percentual, ritmo esperado, quanto falta por dia, histórico dos últimos períodos (contado a partir da criação da meta) e sequência de períodos batidos. Metas e conquistas geram XP e nível. Detalhes e limites dos dados na própria tela.

### Repositório
Nota de saúde (documentação, manutenção, engenharia, apresentação) com critérios e evidências, stack detectada, licença, sinais de testes e CI, e revisão por IA. A nota mede sinais estruturais, **não a qualidade do código**.

### Conta
- Contas próprias: cadastro e login com e-mail e senha (hash Argon2, sessão em cookie HttpOnly, limite de tentativas) e, opcionalmente, "Entrar com GitHub" (OAuth, escopo `read:user`; o token do GitHub não é armazenado). Tela Meu perfil com nome de exibição e troca de senha.
- Ainda **não** há recuperação de senha por e-mail nem confirmação de e-mail (exigem um provedor de envio de e-mails).
- Favoritos, histórico de buscas e lista de perfis acompanhados na conta; importação dos favoritos antigos do navegador.
- Preferências do Overview, exportação dos dados e exclusão da conta.
- Visitantes continuam usando todas as telas de leitura; a IA exige login, para limitar o uso diário.

### Comparar
Perfis ou repositórios lado a lado, com destaque do melhor valor por métrica e comparação por IA entre perfis.

## Stack

| Camada | Tecnologia |
| --- | --- |
| Interface | React 19, React Router, Recharts, CSS próprio com tokens |
| Build | Vite 8, Vitest + Testing Library |
| API | FastAPI, SQLAlchemy 2 assíncrono, Alembic, httpx, APScheduler |
| Banco | PostgreSQL 16 |
| IA | Gemini (streaming SSE), atrás de uma interface de provedor |
| Qualidade | ESLint, Ruff, pytest (+ respx), pip-audit, GitHub Actions |
| Infra | Vercel (front) e um host Python com PostgreSQL (API). Não usa Docker |

## Arquitetura

```mermaid
flowchart LR
  B[Navegador<br/>React + Vite] -->|/api/v1 + cookie| A[API FastAPI]
  A --> P[(PostgreSQL)]
  A -->|REST + GraphQL, ETag| G[API do GitHub]
  A -->|stream| M[Gemini]
  S[Agendador diário] --> A
```

Detalhes em [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) e [docs/DEPLOY.md](docs/DEPLOY.md).

```text
backend/
├── app/api/v1/        # routers (profiles, repos, compare, ai, me, auth, reports)
├── app/services/      # github_client, analytics, repo_health, ai_service, gemini, scheduler...
├── app/models/        # tabelas SQLAlchemy
├── migrations/        # Alembic
└── tests/
src/
├── pages/  components/  context/  hooks/  services/  utils/  styles/
└── __tests__/
```

## Como executar (sem Docker)

**Pré-requisitos:** Node.js 20.19+ ou 22.12+, Python 3.12+ e um PostgreSQL (local ou na nuvem, ver abaixo).

### 1. Banco de dados (escolha uma opção)

**Opção A: PostgreSQL no seu computador.** Instale o PostgreSQL 16 (instalador em postgresql.org/download/windows; guarde a senha do usuário `postgres`). Depois crie o banco, no *SQL Shell (psql)* ou no pgAdmin:

```sql
CREATE USER devdash WITH PASSWORD 'devdash';
CREATE DATABASE devdash OWNER devdash;
```

**Opção B: Neon (nuvem, plano gratuito, nada para instalar).** Crie um projeto em neon.tech e copie a *connection string* do painel. Ela serve como está, inclusive com `?sslmode=require`.

### 2. API

```bash
git clone https://github.com/G-Leao/Github-Dev-dashboard.git
cd Github-Dev-dashboard/backend
python -m venv .venv
.venv\Scripts\activate            # Windows (PowerShell). No Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env             # Linux/macOS: cp .env.example .env
```

Edite `backend/.env`: ajuste `DATABASE_URL` (a opção que você escolheu) e preencha `GEMINI_API_KEY`. Depois:

```bash
alembic upgrade head               # cria as tabelas
python -m uvicorn app.main:app --reload   # API em http://localhost:8000 (documentação em /docs)
```

### 3. Front (outro terminal, na raiz do projeto)

```bash
npm install
npm run dev                        # http://localhost:5173 (o Vite encaminha /api para a API)
```

Abra `http://localhost:5173`, clique em **Entrar → Criar uma conta**. Atalhos na raiz: `npm run api` (sobe a API, com o ambiente virtual ativo) e `npm run db:migrate`.

### Variáveis de ambiente

Ficam em `backend/.env` (modelo em `backend/.env.example`); o front não precisa de nenhuma. A chave do Gemini existe **somente no servidor**. Sem `GITHUB_TOKEN` o limite do GitHub é de 60 requisições por hora e o calendário de contribuições não fica disponível. Para o botão "Entrar com GitHub", crie um OAuth App no GitHub com callback `http://localhost:5173/api/v1/auth/github/callback` e preencha `GITHUB_CLIENT_ID` e `GITHUB_CLIENT_SECRET`.

### Scripts

| Comando | O que faz |
| --- | --- |
| `npm run dev` / `build` / `preview` | Servidor de desenvolvimento, build e preview do front |
| `npm run lint` / `npm test` | ESLint e Vitest |
| `npm run build:check` | Orçamento de tamanho dos chunks (após o build) |
| `npm run api` / `db:migrate` | Sobe a API / aplica as migrações (ambiente virtual ativo) |
| `cd backend && pytest` | Testes do backend (usam um banco separado, definido em `TEST_DATABASE_URL`) |
| `cd backend && ruff check app tests` | Lint do backend |

## Estado de verificação

- Passam no ambiente de desenvolvimento: 77 testes do backend contra PostgreSQL real, 28 do front, ESLint, Ruff, build e orçamento de bundle. O fluxo cadastro, login, sessão após recarregar, troca de nome e logout, e a criação de metas com progresso e conquistas, também foram exercitados no navegador contra a API e o banco reais.
- Chamadas ao GitHub e ao Gemini, o callback do OAuth e o GraphQL foram testados com **respostas simuladas** (respx). Ainda não foram exercitados contra os serviços reais.
- O nome do modelo em `GEMINI_MODEL` precisa ser conferido na documentação do Google; um nome inválido aparece como `AI_MODEL_UNAVAILABLE`.
- O rate limit é em memória: adequado a uma instância.

## Limitações conhecidas

- O GitHub entrega eventos públicos de cerca de 90 dias (até 300). O histórico mais longo só existe a partir do primeiro snapshot salvo.
- A IA vê metadados e sinais calculados (e, na revisão de repositório, não o código-fonte).
- A nota de saúde e a revisão de perfil são heurísticas de apresentação.

## Licença

Defina a licença do projeto antes de publicar (ex.: MIT).
