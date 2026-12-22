<div align="center">

# GitHub Dev Dashboard

### Entenda a evolução de um perfil. Investigue repositórios. Transforme atividade em informação.

Uma plataforma de análise do GitHub que reúne indicadores de desenvolvimento, histórico de evolução, saúde de repositórios, metas, comparações e revisão assistida por inteligência artificial.

**React 19 · Vite 8 · Python · FastAPI · PostgreSQL · Gemini**

[Visão geral](#visão-geral) · [Recursos](#recursos) · [Arquitetura](#arquitetura) · [Tecnologias](#tecnologias) · [Instalação](#começando) · [Deploy](#deploy)

</div>

---

## Visão geral

O **GitHub Dev Dashboard** transforma informações públicas do GitHub em uma experiência de análise estruturada. Em vez de apenas listar repositórios e números, a plataforma organiza dados de perfil, atividade e projetos para ajudar a compreender presença técnica, consistência e evolução ao longo do tempo.

A aplicação combina uma interface React com uma API própria em Python. O backend centraliza a comunicação com o GitHub e com o Gemini, aplica cache, calcula indicadores, persiste dados no PostgreSQL e gerencia as contas dos usuários.

O projeto evoluiu de uma integração direta entre navegador e GitHub para uma arquitetura com backend, banco de dados, autenticação, histórico e serviços especializados.

### O princípio por trás das análises

> **O código calcula. A IA interpreta.**

Indicadores, pontuações, comparações e métricas são calculados pela aplicação. O modelo de IA recebe contexto estruturado produzido pelo backend e ajuda a interpretar os resultados — não é responsável por inventar métricas ou substituir os cálculos da plataforma.

---

## Produto

### Perfil e atividade

Explore um perfil do GitHub por diferentes perspectivas:

- **Overview:** informações do desenvolvedor, repositórios, seguidores, estrelas e distribuição de linguagens.
- **Repositories:** pesquisa, filtros por linguagem, ordenação, inclusão opcional de forks e favoritos.
- **Analytics:** atividade por projeto, consistência, sequências, semanas ativas, distribuição por dia da semana e mapa de calor.
- **Evolution:** histórico de estrelas, seguidores e quantidade de repositórios com base nos snapshots registrados.
- **Profile Review:** avaliação de apresentação do perfil, com critérios, evidências e sugestões de melhoria.
- **Watchlist:** acompanhe perfis de interesse em uma lista persistida na conta.

### Análise de repositórios

Cada repositório pode ser investigado individualmente por meio de indicadores de:

- Documentação e apresentação.
- Manutenção e sinais de atividade.
- Estrutura e práticas de engenharia.
- Stack e tecnologias detectadas.
- Licença, testes e integração contínua.
- Evidências que justificam os indicadores.
- Revisão complementar assistida por IA.

A nota de saúde representa **sinais estruturais observáveis**. Ela não é uma avaliação automática da qualidade do código-fonte.

### Metas, conquistas e progressão

O dashboard também transforma atividade em objetivos acompanháveis.

Usuários autenticados podem criar metas relacionadas a:

- Commits e contribuições.
- Dias ativos e sequências.
- Estrelas recebidas.
- Quantidade de repositórios.
- Repositórios com boa documentação.

O progresso é calculado a partir dos dados disponíveis e apresenta percentual, ritmo esperado, distância até a meta e histórico de períodos. Metas e conquistas também alimentam um sistema de XP e níveis.

### Comparação

Compare perfis ou repositórios lado a lado.

A interface destaca os melhores valores por métrica e oferece comparação entre perfis com apoio da IA, utilizando os dados estruturados pela aplicação.

### Relatórios

Gere relatórios de atividade com janelas de 30 ou 90 dias, incluindo:

- Indicadores calculados para o período.
- Variação entre snapshots disponíveis.
- Resumo da evolução.
- Exportação em Markdown.
- Narrativa complementar opcional por IA.

### AI Opinion

Uma experiência conversacional para explorar os dados de um perfil ou repositório.

- Respostas transmitidas em streaming.
- Cancelamento e nova tentativa.
- Histórico da conversa persistido no navegador.
- Indicação de respostas salvas ou interrompidas.
- Contexto preparado no backend.
- Controle de uso e cache de análises.

---

## Conta e persistência

A aplicação possui autenticação própria, sem depender de um serviço externo de autenticação.

| Recurso | Implementação |
| --- | --- |
| Cadastro e login | E-mail e senha |
| Hash de senha | Argon2 |
| Sessão | Cookie `HttpOnly` com token opaco armazenado como hash no banco |
| Login social | OAuth do GitHub opcional |
| Favoritos | Persistidos na conta |
| Histórico de buscas | Persistido na conta |
| Perfis acompanhados | Watchlist vinculada à conta |
| Preferências | Configurações do Overview |
| Dados pessoais | Exportação e exclusão da conta |
| Segurança de acesso | Limites de tentativas e validação de origem em operações de escrita |

O OAuth do GitHub utiliza o escopo `read:user`. O token de acesso do GitHub não é armazenado pela aplicação.

Visitantes podem utilizar as funcionalidades de leitura. Recursos de IA exigem autenticação por padrão.

**Ainda não implementado:** recuperação de senha por e-mail e confirmação de endereço de e-mail. Essas funcionalidades dependem da integração com um provedor de envio de mensagens.

---

## Arquitetura

A aplicação utiliza uma arquitetura separada entre interface, API, persistência e serviços externos.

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
    FE -->|"API /api/v1 + cookie"| API
    API <--> DB
    API -->|"Cache, ETag e sincronização"| GH
    API -->|"Contexto estruturado e streaming"| AI
    JOB --> API
```

### Frontend

O frontend é uma Single Page Application construída com React e Vite.

Responsabilidades principais:

- Navegação e composição das páginas.
- Visualização de indicadores e gráficos.
- Gerenciamento de autenticação e estado da interface.
- Comunicação com a API própria.
- Exibição de respostas em streaming.
- Testes de componentes e utilitários.

### Backend

A API é construída com FastAPI e organizada em camadas:

| Camada | Responsabilidade |
| --- | --- |
| `api/v1` | Endpoints, validação, autenticação e serialização |
| `services` | Regras de negócio, integração externa e cálculos |
| `models` | Modelos relacionais com SQLAlchemy |
| `core` | Configuração, segurança, erros, logs e limites de uso |
| `migrations` | Evolução do schema com Alembic |
| `tests` | Testes automatizados da API e dos serviços |

### Integração com o GitHub

O backend é o único responsável pelas chamadas à API do GitHub.

A integração utiliza:

- REST e GraphQL.
- Cache persistido no PostgreSQL.
- Requisições condicionais com ETag.
- Paginação.
- Reutilização de dados em caso de falha externa (*stale-if-error*).
- Consolidação de chamadas simultâneas equivalentes.
- Sincronização periódica de dados.

Com `GITHUB_TOKEN`, a aplicação também pode acessar informações adicionais, como calendário de contribuições e distribuição de linguagens por bytes de código.

### Inteligência artificial

A integração com o Gemini fica isolada no backend, por meio de uma interface de provedor.

O fluxo de análise funciona assim:

1. O frontend envia a identificação do perfil ou repositório e a solicitação.
2. O backend busca e organiza o contexto necessário.
3. Os serviços Python calculam os indicadores.
4. O contexto estruturado é enviado ao provedor de IA.
5. A resposta é transmitida ao frontend por Server-Sent Events (SSE).

A implementação também contempla cache de respostas, controle de utilização, limite de análises simultâneas, tratamento de falhas e registro de métricas de execução.

A chave da IA permanece exclusivamente no servidor.

### Persistência

O PostgreSQL armazena informações como:

- Perfis e repositórios sincronizados.
- Snapshots históricos.
- Eventos de atividade e calendário.
- Cache de requisições externas.
- Usuários e sessões.
- Favoritos, buscas e watchlists.
- Metas e progressão.
- Análises e utilização da IA.

O APScheduler pode executar rotinas periódicas de snapshots e retenção de dados.

Mais detalhes: [Arquitetura completa](docs/ARCHITECTURE.md) · [Decisão arquitetural ADR 0001](docs/adr/0001-backend-fastapi-postgres.md).

---

## Tecnologias

<table>
  <tr>
    <td width="180"><strong>Frontend</strong></td>
    <td>React 19 · React Router 7 · Recharts · CSS próprio com design tokens</td>
  </tr>
  <tr>
    <td><strong>Build e testes</strong></td>
    <td>Vite 8 · Vitest · Testing Library · ESLint</td>
  </tr>
  <tr>
    <td><strong>Backend</strong></td>
    <td>Python 3.12+ · FastAPI · Pydantic · HTTPX</td>
  </tr>
  <tr>
    <td><strong>Persistência</strong></td>
    <td>PostgreSQL 16 · SQLAlchemy 2 assíncrono · asyncpg · Alembic</td>
  </tr>
  <tr>
    <td><strong>Inteligência artificial</strong></td>
    <td>Google Gemini · Server-Sent Events (SSE)</td>
  </tr>
  <tr>
    <td><strong>Agendamento</strong></td>
    <td>APScheduler</td>
  </tr>
  <tr>
    <td><strong>Qualidade</strong></td>
    <td>pytest · respx · Ruff · pip-audit · npm audit · GitHub Actions</td>
  </tr>
  <tr>
    <td><strong>Deploy</strong></td>
    <td>Vercel · Host Python · PostgreSQL local ou gerenciado</td>
  </tr>
</table>

---

## Estrutura do projeto

```text
github-dev-dashboard/
│
├── backend/
│   ├── app/
│   │   ├── api/v1/          # Endpoints da API
│   │   ├── core/             # Configuração, segurança e infraestrutura
│   │   ├── db/               # Conexão e sessões do banco
│   │   ├── models/           # Modelos SQLAlchemy
│   │   └── services/         # Regras de negócio e integrações
│   ├── migrations/           # Migrações Alembic
│   ├── tests/                # Testes do backend
│   ├── .env.example          # Modelo de configuração
│   └── requirements.txt
│
├── docs/
│   ├── adr/                  # Registros de decisões arquiteturais
│   ├── ARCHITECTURE.md
│   ├── DEPLOY.md
│   └── ATUALIZACAO.md
│
├── public/                   # Assets públicos
│
├── scripts/                  # Scripts auxiliares
│
├── src/
│   ├── components/           # Componentes reutilizáveis
│   ├── context/              # Contextos globais
│   ├── hooks/                # Hooks da aplicação
│   ├── pages/                # Páginas e funcionalidades
│   ├── services/             # Comunicação com a API
│   ├── styles/               # Estilos e tokens visuais
│   ├── utils/                # Funções auxiliares
│   └── __tests__/             # Testes do frontend
│
├── .github/workflows/        # Integração contínua
├── package.json
├── vite.config.js
└── vercel.json
```

---

## Começando

### Requisitos

Antes de iniciar, tenha instalado:

| Ferramenta | Versão |
| --- | --- |
| Node.js | 20.19+ ou 22.12+ |
| Python | 3.12+ |
| PostgreSQL | 16 recomendado |
| npm | Compatível com a versão do Node.js |

O projeto não exige Docker para desenvolvimento local.

### 1. Obter o projeto

```bash
git clone https://github.com/G-Leao/Github-Dev-dashboard.git
cd Github-Dev-dashboard
```

### 2. Configurar o PostgreSQL

Você pode utilizar uma instalação local ou um banco gerenciado, como o Neon.

Crie um usuário e um banco de dados:

```sql
CREATE USER devdash WITH PASSWORD 'devdash';
CREATE DATABASE devdash OWNER devdash;
```

Se utilizar outro provedor, obtenha a connection string PostgreSQL disponibilizada pelo serviço.

### 3. Configurar o backend

Entre na pasta da API:

```bash
cd backend
```

Crie e ative o ambiente virtual:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

No Linux ou macOS:

```bash
python -m venv .venv
source .venv/bin/activate
```

Instale as dependências:

```bash
pip install -r requirements.txt
```

Crie seu arquivo de ambiente:

```powershell
copy .env.example .env
```

No Linux ou macOS:

```bash
cp .env.example .env
```

Edite `backend/.env` e configure, no mínimo:

```env
ENV=development
FRONTEND_ORIGIN=http://localhost:5173
API_PUBLIC_URL=http://localhost:5173

DATABASE_URL=postgresql://devdash:devdash@localhost:5432/devdash

GEMINI_API_KEY=
GITHUB_TOKEN=
```

Ajuste a connection string conforme o banco utilizado.

**Importante:** `GEMINI_API_KEY`, `GITHUB_TOKEN` e credenciais OAuth são segredos de servidor. Nunca os coloque em variáveis `VITE_` ou no código do frontend.

### 4. Aplicar as migrações

Ainda dentro de `backend/`, com o ambiente virtual ativo:

```bash
alembic upgrade head
```

### 5. Iniciar a API

```bash
python -m uvicorn app.main:app --reload
```

A API ficará disponível em:

- API: `http://localhost:8000`
- Documentação interativa: `http://localhost:8000/docs`

A documentação OpenAPI é desabilitada em produção.

### 6. Iniciar o frontend

Abra outro terminal, retorne à raiz do projeto e instale as dependências:

```bash
npm install
npm run dev
```

A aplicação ficará disponível em:

**http://localhost:5173**

Crie uma conta em **Entrar → Criar uma conta** para acessar os recursos autenticados.

O Vite encaminha as chamadas `/api` para a API local.

---

## Configuração de integrações

### GitHub

A variável `GITHUB_TOKEN` é opcional.

Sem token, a integração utiliza o limite público de requisições do GitHub. Com token, a aplicação pode obter uma cota maior e habilitar recursos adicionais que dependem de autenticação, como o calendário de contribuições.

Para habilitar o login com GitHub:

1. Crie um OAuth App nas configurações de desenvolvedor do GitHub.
2. Configure a URL de callback:

```text
http://localhost:5173/api/v1/auth/github/callback
```

3. Preencha `GITHUB_CLIENT_ID` e `GITHUB_CLIENT_SECRET` no backend.

### Gemini

Configure `GEMINI_API_KEY` no arquivo `backend/.env`.

O modelo é definido por `GEMINI_MODEL`, e um modelo alternativo pode ser informado por `GEMINI_FALLBACK_MODEL`. Confira a disponibilidade do identificador escolhido na documentação atual do Google.

A aplicação mantém a chave no backend e transmite as respostas ao frontend por SSE.

---

## Scripts disponíveis

### Frontend

| Comando | Descrição |
| --- | --- |
| `npm run dev` | Inicia o servidor de desenvolvimento |
| `npm run build` | Gera a versão de produção |
| `npm run preview` | Executa uma prévia do build |
| `npm run lint` | Executa o ESLint |
| `npm test` | Executa os testes do frontend |
| `npm run test:watch` | Executa os testes em modo watch |
| `npm run build:check` | Verifica o orçamento de tamanho dos bundles |

### Backend

Execute os comandos a partir da pasta `backend/`, com o ambiente virtual ativo:

| Comando | Descrição |
| --- | --- |
| `pytest -q` | Executa os testes do backend |
| `ruff check app tests` | Verifica problemas de lint |
| `ruff format --check app tests` | Verifica a formatação |
| `alembic upgrade head` | Aplica as migrações |

### Atalhos na raiz

| Comando | Descrição |
| --- | --- |
| `npm run api` | Inicia a API local |
| `npm run db:migrate` | Aplica as migrações do banco |
| `npm run api:test` | Executa os testes do backend |

Os testes do backend utilizam um banco separado, configurado por `TEST_DATABASE_URL`.

---

## Qualidade e validação

O repositório inclui testes automatizados para as principais áreas da aplicação:

- Autenticação, contas e sessão.
- Endpoints de perfil e dados do GitHub.
- Analytics e cálculos.
- Saúde de repositórios.
- Metas e progressão.
- Serviços e fluxo de IA.
- Scheduler e tarefas periódicas.
- Componentes, filtros, formatação e streaming no frontend.

A integração contínua está configurada em `.github/workflows/ci.yml` e executa verificações de frontend e backend, incluindo testes, lint, build e auditoria de dependências.

As integrações externas são testadas com respostas simuladas em parte da suíte. Isso não equivale a uma validação ponta a ponta de todos os serviços reais.

---

## Deploy

A arquitetura permite hospedar o frontend e o backend separadamente:

| Componente | Hospedagem |
| --- | --- |
| Frontend | Vercel |
| API | Render, Railway, Fly.io ou VPS |
| Banco | PostgreSQL gerenciado ou Neon |
| IA | Google Gemini |

O frontend utiliza as regras de rewrite de `vercel.json` para encaminhar `/api` ao host da API.

Antes de publicar:

1. Substitua o destino de API de exemplo em `vercel.json` pelo endereço real do backend.
2. Configure as variáveis de ambiente no host da API.
3. Defina `ENV=production`.
4. Configure `FRONTEND_ORIGIN` e `API_PUBLIC_URL` com os endereços públicos corretos.
5. Configure o banco PostgreSQL.
6. Execute `alembic upgrade head` durante o deploy.
7. Configure o comando de inicialização do servidor.
8. Habilite `SCHEDULER_ENABLED=true` em apenas uma instância.

Em produção, a aplicação exige configuração segura e desabilita o login de desenvolvimento e a documentação interativa da API.

O passo a passo detalhado está em [docs/DEPLOY.md](docs/DEPLOY.md).

---

## Limitações e transparência dos dados

O dashboard trabalha com dados disponibilizados pelo GitHub e com o histórico que a própria aplicação conseguiu registrar. Algumas métricas, portanto, possuem limites importantes:

- **Eventos públicos:** o GitHub disponibiliza uma janela limitada de eventos públicos, de aproximadamente 90 dias e até 300 eventos.
- **Histórico:** a evolução de longo prazo começa no primeiro snapshot salvo pelo dashboard. Não há reconstrução automática de dados anteriores.
- **Calendário e linguagens:** determinadas informações adicionais dependem de `GITHUB_TOKEN`.
- **Análise por IA:** o modelo recebe metadados e indicadores calculados; na revisão de repositório, não recebe o código-fonte.
- **Notas:** as avaliações de perfil e saúde são heurísticas baseadas em sinais observáveis, não certificações de qualidade.
- **Rate limit:** o controle de uso em memória é adequado a uma única instância da API. Ambientes com múltiplas instâncias exigem uma estratégia compartilhada.

A interface deve ser interpretada considerando a origem, a janela e a disponibilidade dos dados apresentados.

---

## Decisões de engenharia

Algumas decisões importantes do projeto estão documentadas para manter a arquitetura compreensível e evolutiva:

- **Backend próprio:** centraliza integrações, autenticação, cache e persistência.
- **PostgreSQL:** mantém dados relacionais, snapshots e cache em uma única camada de persistência.
- **Serviços especializados:** separa cálculos, sincronização, análises e integração com IA.
- **IA desacoplada:** o provedor fica atrás de uma interface, reduzindo o acoplamento ao Gemini.
- **Métricas determinísticas:** os cálculos permanecem no código; a IA atua na interpretação.
- **Sem Docker no fluxo local:** desenvolvimento feito com ambiente virtual Python e PostgreSQL local ou gerenciado.

Registro principal: [ADR 0001 — FastAPI e PostgreSQL](docs/adr/0001-backend-fastapi-postgres.md).

---

## Roadmap

Possíveis evoluções técnicas, sem representar funcionalidades já entregues:

- [ ] Recuperação de senha e confirmação de e-mail.
- [ ] Rate limiting compartilhado entre múltiplas instâncias.
- [ ] Validação ponta a ponta das integrações com GitHub e Gemini em ambiente real.
- [ ] Ampliação do histórico conforme a coleta de snapshots evoluir.
- [ ] Capturas de tela atualizadas com dados reais da aplicação.

---

## Screenshots

As capturas de tela devem ser adicionadas em `docs/screenshots/` para documentar a experiência real da aplicação.

Sugestão de sequência:

| Tela | O que apresentar |
| --- | --- |
| Overview | Perfil, indicadores e distribuição de linguagens |
| Analytics | Atividade, consistência e mapa de calor |
| Repository | Detalhes e nota de saúde |
| Evolution | Histórico e snapshots |
| Goals | Metas, conquistas e progressão |
| AI Opinion | Conversa e revisão assistida por IA |

---

## Licença

Nenhuma licença open source foi definida no repositório até o momento. Defina e adicione um arquivo `LICENSE` antes de declarar permissões de uso, modificação ou distribuição.

---

<div align="center">

**GitHub Dev Dashboard**

Construído para transformar dados do GitHub em contexto, análise e evolução.

[GitHub Repository](https://github.com/G-Leao/Github-Dev-dashboard)

</div>
