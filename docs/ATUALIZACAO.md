# Atualização para contas próprias, sem Docker

Esta versão troca o login do Supabase por contas na própria API e não usa Docker.

## O que muda em relação à versão com Supabase

Arquivos que **desaparecem**:

- `src/lib/supabaseClient.js`, `src/hooks/useSupabaseAuth.js`, `src/hooks/useProfile.js`, `src/services/session.js`, `src/__tests__/session.test.js`
- `.env.example` da raiz (o front não usa mais variáveis de ambiente)
- `docker-compose.yml`, `backend/Dockerfile`, `backend/.dockerignore`
- `backend/app/core/supabase_auth.py`, `backend/tests/test_supabase_auth.py`

A dependência `@supabase/supabase-js` sai do `package.json`; no backend, `pyjwt` dá lugar a `argon2-cffi`.

## Como aplicar

1. Na pasta do repositório, apague tudo **exceto** `.git` e seus arquivos `.env` (`backend/.env`).
2. Copie o conteúdo da pasta nova para dentro do repositório.
3. Rode `npm install` e, em `backend`, `pip install -r requirements.txt` (com o ambiente virtual ativo).
4. Ajuste `backend/.env` conforme `backend/.env.example` e rode `alembic upgrade head`. A migração 0003 troca a coluna `external_id` por `email` e `password_hash`.
5. `git status`, `git add -A`, commit e push. O CI roda lint, testes e build.

## O que não é migrado

Favoritos, histórico de busca e nomes de exibição que estavam no Supabase não são importados. As contas precisam ser criadas de novo no app. O projeto no Supabase pode ser apagado.
