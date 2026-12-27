# Plano de evolução — cache e comparação de perfis

Plano em fases, no mesmo molde do Sistema-PRO: cada fase tem escopo fechado,
validação própria e um PR próprio. Uma fase só começa depois que a anterior
for revisada e mergeada.

## Estado encontrado (25/12/2026)

Antes de planejar, o código foi conferido. Muita coisa já existe:

- **Cache do GitHub já existe no PostgreSQL** (`github_cache`): TTL por recurso
  (perfil 15 min, repositórios 30 min, eventos 5 min, GraphQL/detalhes 6 h),
  requisições condicionais com ETag (304 renova sem gastar cota),
  *stale-if-error* (se o GitHub falha, serve o último dado e marca `stale`) e
  coalescência de chamadas idênticas simultâneas.
- **Comparar já existe** no front (`/compare`, menu "Comparar") e no back
  (`GET /compare/profiles` e `GET /compare/repos`): tabela lado a lado com
  destaque do melhor valor por métrica, para perfis e para repositórios.
- **Opinião da IA na comparação já existe parcialmente**: o painel
  "Comparação com IA" chama `POST /ai/ask` com `kind: "compare"`, o contexto
  dos dois perfis é montado no servidor e a resposta do Gemini
  (`gemini-3.5-flash-lite`) chega por streaming, com cache da análise no banco.

Os gargalos reais hoje são outros:

1. Não há cache em memória: mesmo com o dado válido no PostgreSQL, cada
   consulta abre sessão e lê a tabela `github_cache` (o banco também pode
   estar frio, ex.: Neon).
2. A sincronização de um perfil busca usuário, repositórios, eventos e
   GraphQL **em sequência** e, a cada 5 minutos (`sync_min_interval`),
   **reescreve tudo** no banco (perfil, todos os repositórios, eventos,
   ~365 dias de contribuições, linguagens e snapshots) mesmo quando nenhum
   payload mudou — os TTLs do cache são maiores que o intervalo de sync.
3. Toda leitura de perfil grava `last_viewed_at` e faz commit, mesmo sendo
   uma leitura repetida segundos depois.
4. Na comparação, os dois lados são carregados em sequência, as linguagens
   principais vêm na resposta mas não são exibidas, não há avatar/nome/link
   dos perfis, um lado inválido derruba a comparação inteira e a URL não
   guarda os perfis comparados.
5. A opinião da IA exige login e clique manual, e quando a IA está
   indisponível o usuário só vê a mensagem de erro — sem um resumo honesto
   gerado a partir dos números já calculados.

Observação honesta sobre o cold start: nenhum cache no backend acorda o
Render gratuito — a primeira requisição depois do serviço dormir continua
demorando enquanto o processo sobe. O cache reduz o trabalho **depois** que
ele acorda (e nas visitas seguintes). Mostrar o último dado salvo no front
enquanto a API acorda entra no polimento da Fase 3.

## Fase 1 — Cache das consultas ao GitHub no backend ✅

**Concluída e mergeada** (PR #6, 26/12/2026).

Base que acelera tudo, incluindo a comparação das fases seguintes.

Escopo fechado:

- Cache em memória (LRU com limite configurável) na frente do cache em
  PostgreSQL: acerto em memória não toca banco nem GitHub; acerto no banco
  (ex.: logo após o cold start) popula a memória. Entrada vencida continua
  guardada como reserva para ETag e *stale-if-error*.
- Falha ao ler/gravar o cache no banco não derruba a requisição quando há
  dado em memória ou resposta do GitHub.
- Um 304 renova só a validade, sem fingir que o payload é novo
  (`fetched_at` continua sendo quando o dado foi obtido); a retenção passa a
  limpar pela validade vencida, não pela idade do payload.
- Sincronização em paralelo: depois de confirmar o usuário, repositórios,
  eventos e GraphQL são buscados ao mesmo tempo.
- Se nenhum payload é mais novo que a última sincronização (e o snapshot do
  dia já existe), a sincronização não reescreve as tabelas — só atualiza o
  marcador de sincronização.
- `last_viewed_at` só é gravado se estiver velho (1 h), em vez de commit em
  toda leitura.
- Contadores do cache em memória expostos em `GET /api/v1/rate-limit`
  (campo novo, sem quebrar o contrato existente).
- Testes novos do cliente do GitHub (memória, banco, ETag/304, stale, LRU).

Fora da Fase 1: qualquer mudança no front, na comparação ou na IA.

Validação: `ruff check`/`ruff format --check`, pytest do backend (CI, com
PostgreSQL), testes/lint/build do front sem regressão.

## Fase 2 — Comparar dois perfis lado a lado, completo ✅

**Concluída e mergeada** (PR #7, 26/12/2026). Entregue conforme o escopo abaixo, com dois ajustes
ao código real: a comparação de repositórios ganhou o mesmo carregamento em
paralelo e isolamento de erro por lado (paridade visual), e a sincronização
ganhou uma trava por login — sem ela, dois repositórios do mesmo dono
comparados em paralelo disputavam o insert do perfil. Um lado que falha
devolve `items[i] = null` e `errors[i]` com código/mensagem (HTTP 200);
formato inválido e mesmo perfil/repositório dos dois lados continuam 422.

Escopo fechado:

- Carregar os dois lados em paralelo no backend; erro de um lado (ex.:
  usuário inexistente) não apaga o outro — a resposta indica qual lado falhou.
- Exibir o que a API já devolve e hoje não aparece: linguagens principais de
  cada perfil; e enriquecer os itens com avatar, nome, link, seguindo,
  idade da conta e repositórios com descrição/estrelas em destaque.
- Validação amigável no front: mesmo perfil dos dois lados, campos vazios,
  colar URL do GitHub; botão para inverter os lados.
- URL compartilhável (`/compare?a=...&b=...`) e estado de carregamento no
  padrão visual existente, sem emoji, com os ícones próprios do projeto
  (não há dependência de ícones externa hoje).
- Testes do endpoint de comparação e da página/utilitários.

Fora da Fase 2: opinião da IA (Fase 3) e comparação de repositórios além do
que já existe, salvo ajustes de paridade visual.

Validação: pytest do backend, testes/lint/build do front, conferência visual
da página com dois perfis reais.

## Fase 3 — Opinião da IA na comparação + polimento ✅

**Concluída e mergeada** (PR #8, 26/12/2026). Entregue conforme o escopo abaixo: o
resumo sem IA é calculado no servidor (`summary` na resposta da comparação,
também para repositórios) e aparece para visitante deslogado, quando a IA
não está configurada (a tela sabe pelo `configured` de `GET /ai/quota`, sem
precisar clicar e falhar) e quando a geração erra ou bate na cota; com a IA
funcionando, ele fica recolhido em "Ver o resumo dos números (sem IA)". O
prompt `compare` subiu para a versão 2.1 (invalida o cache de análises) e o
contexto ganhou `comparacao_calculada` (diferenças, linguagens em comum/de
um lado só, idade das contas). No cold start, a Overview guarda a última
resposta do perfil no navegador e a exibe com aviso enquanto atualiza,
leituras GET repetem após falha de rede/502/503/504 com espera crescente
(escrita nunca repete) e carregamentos longos avisam que o servidor
gratuito pode levar até cerca de um minuto para acordar.

Escopo fechado:

- Revisar o prompt `compare` e o contexto dos dois perfis (números já
  calculados, sem vencedor absoluto), mantendo o modelo configurado
  (`gemini-3.5-flash-lite`) e o cache de análises existente.
- Fallback honesto quando a IA estiver indisponível (sem chave, cota, erro
  do provedor ou usuário deslogado): mostrar um resumo determinístico gerado
  dos números da comparação, rotulado como resumo sem IA — nunca fingir que
  é opinião do modelo.
- Polimento da abertura da demo: guardar a última resposta de perfil no
  front e exibi-la enquanto a API acorda do cold start, com aviso de que
  está atualizando; mensagem clara quando o servidor está acordando.
- Testes do fallback e do fluxo de IA da comparação (provedor mockado).

Validação: pytest do backend, testes/lint/build do front, teste manual do
fluxo com e sem IA disponível.

## Fase 4: exportar a comparação em Markdown

Depois das três fases, a comparação completa só existia na tela e no link
compartilhável. Quem queria guardar ou colar o resultado em outro lugar
precisava copiar a tabela na mão. O relatório de evolução já exportava em
Markdown; a comparação passa a fazer o mesmo.

Escopo fechado:

- Botão "Baixar Markdown" na página Comparar, visível quando há uma
  comparação carregada, reaproveitando o download que Relatórios e
  Configurações já usam. Nenhuma chamada nova à API: o arquivo é montado no
  front a partir dos dados que já estão na tela.
- O arquivo traz os dois lados (perfil com linguagens e repositórios em
  destaque, ou repositório com nota de saúde, linguagem e tópicos), a tabela
  de métricas com o melhor valor em negrito, o resumo dos números sem IA
  quando ele existe, a data de geração e o link compartilhável para
  reproduzir a comparação.
- Um lado que falhou entra no arquivo com a mensagem de erro e "sem dado" na
  tabela, sem apagar o outro lado, igual à tela.
- Texto vindo do GitHub (bio, descrição, tópicos) é escapado para não
  quebrar a tabela nem a estrutura do Markdown.
- Testes da geração do arquivo (perfis, repositórios, lado com erro) e do
  botão na página.

Fora da Fase 4: exportar a opinião da IA (ela é gerada sob demanda e pode
mudar; o arquivo registra os números e o resumo determinístico) e qualquer
mudança no backend.

Validação: testes/lint/build do front e pytest do backend sem regressão.

## Ordem e regra de execução

Fase 1 → revisão/merge → Fase 2 → revisão/merge → Fase 3. Cada fase virou uma
branch e um PR para a `main`, com merge manual depois da revisão. As três
fases foram concluídas e mergeadas em 26/12/2026 (PRs #6, #7 e #8).
