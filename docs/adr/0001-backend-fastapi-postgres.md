# ADR 0001: backend em Python (FastAPI) com PostgreSQL

**Status:** aceito

## Contexto
O front chamava o GitHub direto do navegador (60 req/h por IP, sem cache) e a IA via função serverless sem persistência. Faltavam histórico, cache compartilhado, login e controle de custo da IA.

## Decisão
Backend FastAPI + SQLAlchemy 2 assíncrono + PostgreSQL + Alembic. Sem Docker: o ambiente local usa um virtualenv e um PostgreSQL local ou Neon. O Gemini fica atrás de uma interface (`GeminiProvider`) para permitir troca de provedor.

## Por que não manter Node
A alternativa técnica equivalente era Fastify/Express + Prisma. Python foi escolhido porque o domínio é de análise de dados (estatísticas, sinais, relatórios), FastAPI dá validação e OpenAPI por padrão, e há o objetivo explícito de ganhar experiência em back-end Python. Não houve perda técnica: o suporte assíncrono, o ecossistema de testes (pytest + respx) e o driver PostgreSQL atendem o mesmo caso.

## Por que PostgreSQL
Dados relacionais (perfis, repositórios, favoritos), consultas por período, JSONB para detalhes de análise e índice único parcial para o cache de IA.

## Consequências
Mais uma peça para operar (API + banco). Rate limit em memória limita a uma instância até ser trocado.

## Atualização: contas próprias
O login passou a ser da própria API (e-mail e senha com Argon2 + GitHub opcional), em vez de um serviço terceiro. Motivo: menos peças externas para operar, dados do usuário no mesmo banco e controle total da sessão. Custo assumido: recuperação de senha e confirmação de e-mail exigem um provedor de envio de e-mails e ficaram de fora.
