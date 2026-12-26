# Arquitetura

```mermaid
flowchart LR
  B[Navegador<br/>React + Vite] -->|/api/v1, cookie de sessão| A[API FastAPI]
  A --> P[(PostgreSQL)]
  A -->|REST + GraphQL, ETag| G[API do GitHub]
  A -->|streamGenerateContent| M[Gemini]
  S[Agendador<br/>APScheduler] --> A
```

## Princípios

- **O servidor é o único cliente do GitHub e do Gemini.** O navegador nunca recebe chaves nem fala com essas APIs. Isso permite cache compartilhado, uma cota de GitHub previsível e histórico.
- **O código calcula, o modelo interpreta.** Estatísticas, nota de saúde e comparações são calculadas em Python; a IA só recebe o resultado e escreve a interpretação.
- **Contas na própria API.** Cadastro e login por e-mail e senha (Argon2, mensagem igual para e-mail inexistente e senha errada, limite de tentativas por IP e por e-mail) e login opcional com GitHub. A sessão é um token opaco guardado como hash no banco e enviado em cookie `HttpOnly` + `SameSite=Lax`; métodos que alteram dados exigem `Origin` do front.
- **Mesma origem.** Em dev o Vite faz proxy de `/api`; em produção o Vercel reescreve `/api` para a API, o que dispensa CORS.

## Backend (`backend/app`)

| Camada | Conteúdo |
|---|---|
| `api/v1` | Routers finos: validação, dependências (usuário, rate limit), serialização |
| `services` | Regras: `github_client`, `sync_service`, `analytics`, `repo_health`, `profile_review`, `report_service`, `context_builder`, `prompts`, `gemini`, `ai_service`, `scheduler` |
| `models` | SQLAlchemy 2 (assíncrono). Migrações com Alembic |
| `core` | Configuração, erros tipados, logs JSON com `request_id`, rate limit, hash de senha e sessões |

### Cliente do GitHub
Cache em duas camadas: memória do processo (LRU, `CACHE_MEMORY_MAX_ENTRIES`) na frente da tabela `github_cache` no PostgreSQL, que sobrevive a reinícios e popula a memória no primeiro acesso. Requisições condicionais (ETag; um 304 renova só a validade, sem gastar cota), TTL por recurso, *stale-if-error* (se o GitHub falha, serve o último dado salvo e marca `stale`), coalescência de chamadas idênticas simultâneas, paginação completa e GraphQL (calendário de contribuições, fixados, bytes por linguagem) quando há `GITHUB_TOKEN`. A sincronização busca repositórios, eventos e GraphQL em paralelo e não reescreve as tabelas quando nenhum payload mudou desde a última sincronização. O plano em fases de cache/comparação está em `docs/PLANO.md`.

### IA
1. O cliente envia só `login`, `kind` e a pergunta (até 500 caracteres) mais até 6 turnos de histórico. O contexto é montado no servidor.
2. Chave de cache = `sha256(kind, login, versão dos dados, pergunta normalizada, modelo)` + versão do prompt. Respostas truncadas ou com histórico não entram no cache.
3. Cota diária por usuário (`ai_usage`), limite por minuto, uma análise simultânea por usuário e semáforo global.
4. Streaming SSE (`stage`, `delta`, `done`, `error`). Prazo até o primeiro trecho e prazo total; no máximo 1 retry com *jitter* para 429/503/timeout; sem laço de regeneração. `MAX_TOKENS` vira aviso de resposta cortada.
5. Cada chamada grava latência, tempo até o primeiro token, tentativas e tokens em `ai_analyses`.

### Banco
Perfis, repositórios (com linguagens), snapshots diários de perfil, eventos de atividade, calendário, cache HTTP, usuários/sessões, favoritos, histórico de buscas, lista de acompanhamento, análises de IA e uso diário. O job diário gera snapshots e aplica retenção (eventos 365 dias, análises 90 dias, perfis ociosos sem favoritos/acompanhamento).

## Limitações conhecidas
- Rate limit em memória: correto para uma instância. Com várias, mover para Redis/Postgres.
- Os eventos públicos do GitHub cobrem cerca de 90 dias / 300 eventos; o histórico mais longo só existe a partir do primeiro snapshot salvo.
- A nota de saúde mede sinais estruturais, não a qualidade do código.
