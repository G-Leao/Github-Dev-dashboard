import { Link } from "react-router-dom";
import { LEGAL_CONTACT_EMAIL, LEGAL_UPDATED_LABEL, LEGAL_VERSION } from "../utils/legal";

const PRIVACY_SECTIONS = [
  {
    title: "1. Quem mantém o Dev Dash",
    body: [
      "Eu, Gustavo Leão Mota, mantenho o GitHub Dev Dashboard, que chamo de Dev Dash nesta página. É um projeto pessoal em desenvolvimento, sem cobrança, assinatura, publicidade ou venda de dados pessoais hoje.",
      "Para falar sobre privacidade, escreva para Dev.g.leao@gmail.com. Eu recebo e respondo os pedidos por esse canal. Não afirmo auditoria externa nem conformidade total com a LGPD. Esta página descreve o que o código faz hoje e os limites que eu conheço.",
    ],
  },
  {
    title: "2. Resumo honesto",
    list: [
      "Você pode pesquisar perfis públicos do GitHub sem criar conta.",
      "A conta é opcional e serve para guardar favoritos, buscas, acompanhamento, metas, preferências e análises de IA.",
      "Dados públicos do GitHub ficam em cache e em snapshots no banco para montar histórico, evolução, metas e desempenho.",
      "A IA só entra quando você aciona um recurso de IA. Nesse caso, envio o contexto calculado e a sua pergunta ao Google Gemini.",
      "Não uso cookies de publicidade nem analytics de terceiros no código atual.",
      "Na tela Conta você pode exportar seus dados em JSON e excluir a conta. A seção de retenção e exclusão explica o que pode permanecer desvinculado por um tempo.",
    ],
  },
  {
    title: "3. Dados da conta",
    body: [
      "No cadastro por e-mail, guardo seu e-mail, seu nome de exibição quando você informa, a data de criação da conta, a última atividade registrada e a sua senha somente como hash Argon2. Eu não guardo a senha em texto puro e não consigo ler a sua senha original.",
      "No login com GitHub, uso o escopo read:user e guardo o id, o login, o nome e o avatar que o GitHub devolve. O token OAuth do GitHub é usado só para ler esses dados no retorno do login e não é armazenado.",
      "Também guardo o registro de aceite destes textos quando ele acontece, com a versão aceita e a data e hora do aceite. Contas criadas antes deste registro e contas que entram pelo GitHub podem ficar sem esse registro até aceitarem a versão vigente na tela Conta.",
      "Na conta ficam ainda favoritos e notas, histórico de buscas, lista de acompanhamento, metas, preferências, uso diário de IA e análises de IA com a pergunta, o resultado, o modelo usado, a contagem de tokens e os tempos registrados.",
    ],
  },
  {
    title: "4. Dados públicos do GitHub, cache e snapshots",
    body: [
      "A busca e a análise usam dados públicos da API do GitHub. Isso inclui perfil, bio, empresa, localização, blog, avatar, repositórios públicos, linguagens, eventos públicos e contribuições públicas quando a API entrega esses dados.",
      "Esses dados públicos ficam salvos em PostgreSQL no Neon como cache de respostas e snapshots diários. Eu uso esse histórico para mostrar evolução, calcular métricas, acompanhar metas e reduzir chamadas repetidas à API do GitHub.",
      "Um perfil público pode continuar em cache ou em snapshot mesmo que a pessoa dona dele nunca tenha criado conta no Dev Dash. Se você é a pessoa dona de um perfil e quer contestar esse tratamento, escreva para Dev.g.leao@gmail.com informando o login. Eu avalio o pedido e respondo pelo mesmo canal.",
    ],
  },
  {
    title: "5. Finalidades e bases legais",
    list: [
      "Criar e manter a conta, autenticar o acesso e guardar favoritos, buscas, acompanhamento, metas e preferências: execução do serviço que você pede ao usar a conta.",
      "Buscar, organizar e analisar dados públicos do GitHub, com cache e snapshots: legítimo interesse em operar a ferramenta, reduzir chamadas à API e mostrar evolução ao longo do tempo, sem usar esses dados para publicidade ou venda.",
      "Segurança, prevenção de abuso, limites de uso e registros técnicos mínimos: legítimo interesse e cumprimento de obrigações legais quando aplicável.",
      "Recursos de IA acionados por você: execução da funcionalidade solicitada. Você pode simplesmente não acionar a IA.",
      "Aceite dos Termos de Uso e ciência desta política no cadastro: registro da relação de uso do serviço. Esse aceite não é um consentimento genérico para qualquer tratamento futuro.",
      "Quando um tratamento novo depender de consentimento, eu peço esse consentimento de forma separada e você pode revogar pelo canal de contato, sem prejuízo do tratamento anterior feito com base válida.",
    ],
  },
  {
    title: "6. Inteligência artificial",
    body: [
      "Quando você aciona a Opinião IA, a comparação com IA ou outro recurso de IA, eu envio ao Google Gemini um contexto calculado a partir de dados públicos do perfil ou do repositório. Esse contexto pode incluir métricas, linguagens, atividade, evolução, repositórios selecionados e a pergunta que você escreveu. Na comparação, envio os contextos dos dois lados comparados.",
      "Eu não envio a sua senha nem o token de sessão para a IA. Evite colar segredos, tokens ou dados pessoais sensíveis na pergunta, porque a pergunta entra no contexto enviado e pode ficar salva na sua conta e em cache de análise.",
      "O resultado da IA pode ficar salvo em cache e, quando você está logado, na sua conta, junto da pergunta, do modelo, dos tokens e dos tempos. A IA pode errar, omitir contexto e interpretar números de forma incorreta. Confira sempre no GitHub antes de tomar uma decisão. Eu não uso a IA para decidir sozinha algo que produza efeito jurídico ou impacto semelhante sobre você.",
    ],
  },
  {
    title: "7. Compartilhamento e operadores",
    body: [
      "Eu não vendo dados pessoais e não compartilho dados para publicidade. Para a demo funcionar, uso estes serviços:",
    ],
    list: [
      "Vercel: hospedagem do frontend.",
      "Render: hospedagem da API.",
      "Neon: banco PostgreSQL onde ficam conta, cache, snapshots e análises.",
      "GitHub: fonte dos dados públicos e login opcional.",
      "Google Gemini: processamento dos recursos de IA quando você os aciona.",
    ],
    after: [
      "Esses serviços podem processar dados fora do Brasil, conforme a infraestrutura de cada um. Cada serviço também trata dados conforme os próprios termos e a própria política. Posso compartilhar dados quando uma ordem legal válida exigir ou para proteger direitos, segurança e a operação do serviço, sempre no limite necessário.",
    ],
  },
  {
    title: "8. Cookies e armazenamento no navegador",
    list: [
      "Cookie de sessão: mantém você logado. Ele é HttpOnly, usa SameSite Lax e usa Secure conforme a configuração do ambiente. O token de sessão fica no banco somente como hash e a validade padrão é de 14 dias.",
      "Cookie temporário de estado OAuth: protege o login com GitHub contra falsificação e dura 10 minutos.",
      "localStorage: último login pesquisado, favoritos de visitante, cache da última visão geral de perfil por até 7 dias, conversa recente da Opinião IA por perfil e preferência de instalação do aplicativo quando você dispensa o convite.",
      "Cache do service worker: arquivos estáticos do PWA para abrir mais rápido e funcionar de forma limitada sem rede. A API não entra nesse cache.",
    ],
    after: [
      "Você pode limpar cookies e dados do site no navegador. Ao fazer isso, a sessão local cai e os itens guardados só no aparelho somem. Isso não apaga a conta nem os dados salvos no servidor.",
    ],
  },
  {
    title: "9. Retenção, exportação e exclusão",
    body: [
      "A retenção configurada hoje é esta: eventos públicos e histórico de buscas por até 365 dias, análises de IA por até 90 dias, perfis públicos ociosos removidos pela rotina de retenção após o prazo configurado, sessões expiradas limpas e cache vencido limpo. A rotina roda pelo agendador ou na inicialização da API, conforme a configuração da instância, então não prometo remoção em um instante exato.",
      "Na tela Conta você exporta seus dados em JSON e exclui a conta. A exportação reúne dados da conta, registro de aceite quando ele existe, preferências, favoritos, histórico de buscas, acompanhamento, metas, uso de IA e análises de IA com pergunta e resultado.",
      "Excluir a conta exige a confirmação digitada e, quando a conta tem senha, a senha atual. A exclusão remove os dados ligados ao seu usuário, como sessões, favoritos, buscas, acompanhamento, metas, preferências, uso diário de IA e as análises de IA da conta, incluindo pergunta e resultado. O limite que permanece é outro: dados públicos de perfil do GitHub em cache e snapshots não são apagados só porque você excluiu a sua conta, porque eles descrevem o perfil público pesquisado e seguem a rotina de retenção própria.",
      "Cópias em backup dependem do plano do Neon. Eu não prometo um backup automatizado próprio nem restauração em prazo garantido.",
    ],
  },
  {
    title: "10. Seus direitos e como exercer",
    body: [
      "Você pode pedir confirmação de tratamento, acesso, correção de dados incompletos ou desatualizados, anonimização, bloqueio ou eliminação de dados desnecessários ou tratados em desconformidade, portabilidade quando aplicável, informação sobre compartilhamento, revogação de consentimento quando ele for a base do tratamento e oposição a tratamento feito com base em legítimo interesse, nos termos da LGPD.",
      "Parte disso você faz direto no Dev Dash: corrigir nome e preferências, limpar o histórico de buscas, exportar os dados e excluir a conta na tela Conta. Para o restante, escreva para Dev.g.leao@gmail.com. Eu posso pedir informações mínimas para confirmar que o pedido é seu e evitar entregar dados à pessoa errada. Respondo no menor prazo viável e aviso se precisar de mais tempo ou de alguma informação adicional.",
      "Você também pode peticionar à Autoridade Nacional de Proteção de Dados, a ANPD, se entender que um pedido não foi atendido como deveria.",
    ],
  },
  {
    title: "11. Segurança e limites",
    body: [
      "As medidas que existem hoje incluem hash Argon2 para senha, sessões opacas com hash no banco, cookie HttpOnly, proteção CSRF por origem, CORS restrito, limite de tentativas e de requisições, headers de segurança, HSTS em produção, CSP no frontend e validação de entrada.",
      "Os logs de requisição registram método, caminho, duração e identificador da requisição. Não prometo que um log de infraestrutura nunca contenha algum dado pessoal, porque os provedores também geram registros próprios de operação e segurança.",
      "Nenhum sistema é totalmente seguro. Use uma senha única para o Dev Dash, não reutilize a senha do seu e-mail e encerre a sessão em aparelhos compartilhados. Se você suspeitar de acesso indevido à sua conta, troque a senha e me avise pelo e-mail de contato.",
    ],
  },
  {
    title: "12. Incidentes",
    body: [
      "Se eu identificar um incidente de segurança com dados pessoais, vou conter o problema, avaliar o alcance e comunicar a ANPD e as pessoas afetadas quando a lei exigir ou quando o risco justificar o aviso. O aviso vai dizer, no limite do que eu souber naquele momento, o que aconteceu, quais dados podem ter sido afetados e quais medidas foram tomadas.",
    ],
  },
  {
    title: "13. Crianças e adolescentes",
    body: [
      "O Dev Dash não é direcionado a crianças e eu não peço a idade no cadastro. Adolescentes devem usar o serviço com conhecimento e acompanhamento de quem responde por eles. Se eu souber que uma conta pertence a uma criança sem o consentimento adequado de quem responde por ela, posso remover a conta e os dados ligados a ela.",
    ],
  },
  {
    title: "14. Alterações desta política",
    body: [
      "Posso atualizar esta política quando o produto, os operadores ou a lei mudarem. Cada versão tem data própria nesta página. Mudança relevante aparece aqui e, quando fizer sentido, na tela Conta, para você registrar o aceite da nova versão. A versão vigente é a que está publicada nesta página.",
    ],
  },
];

const TERMS_SECTIONS = [
  {
    title: "1. O que é o Dev Dash",
    body: [
      "Eu, Gustavo Leão Mota, mantenho o GitHub Dev Dashboard, o Dev Dash, como projeto pessoal em desenvolvimento. Ele organiza dados públicos do GitHub em painéis de perfil, repositórios, evolução, metas, comparação e análise assistida por IA.",
      "Ao criar uma conta por e-mail, você aceita estes Termos de Uso e declara ciência da Política de Privacidade. Quem usa sem conta também deve respeitar estes termos na parte que se aplica ao uso público. Contas antigas e contas que entram pelo GitHub podem registrar o aceite da versão vigente na tela Conta.",
    ],
  },
  {
    title: "2. Gratuidade atual",
    body: [
      "Hoje o Dev Dash é gratuito. Não há cobrança, assinatura, publicidade ou venda de dados pessoais. Se um dia eu criar um plano pago, aviso antes, explico o que muda e nada é cobrado sem contratação expressa sua.",
    ],
  },
  {
    title: "3. Conta e responsabilidade pelo acesso",
    list: [
      "Informe um e-mail válido e guarde a sua senha com cuidado. A atividade feita com a sua sessão é atribuída à sua conta.",
      "Não compartilhe a sua senha e encerre a sessão em aparelhos de outras pessoas.",
      "Avise pelo e-mail Dev.g.leao@gmail.com se suspeitar de uso indevido da sua conta.",
      "Você pode excluir a conta na tela Conta. A exclusão segue os limites explicados na Política de Privacidade, incluindo dados públicos em cache e snapshots que seguem a retenção própria.",
    ],
  },
  {
    title: "4. Uso permitido",
    body: [
      "Você pode usar o Dev Dash para pesquisar perfis e repositórios públicos, acompanhar evolução, montar metas, comparar perfis ou repositórios e pedir análises de IA dentro dos limites de uso exibidos ou aplicados pelo serviço.",
    ],
  },
  {
    title: "5. Uso proibido",
    list: [
      "Acessar conta, sessão ou dados de outra pessoa sem autorização.",
      "Contornar limite de requisições, limite de IA, autenticação, proteção CSRF ou qualquer controle de segurança.",
      "Automatizar acesso de forma abusiva, sobrecarregar a API ou usar o Dev Dash para coletar dados pessoais em massa.",
      "Usar dados obtidos aqui para assédio, spam, discriminação, perseguição ou qualquer finalidade ilícita.",
      "Enviar conteúdo ilícito, código malicioso ou segredos de terceiros nos campos do serviço, incluindo a pergunta para a IA.",
      "Se passar por outra pessoa, pelo GitHub ou por mim, ou sugerir afiliação que não existe.",
      "Revender o acesso ao serviço ou apresentar os relatórios como se fossem documentos oficiais do GitHub.",
    ],
  },
  {
    title: "6. Disponibilidade e limites externos",
    body: [
      "O Dev Dash depende da API do GitHub, que tem limites de requisição e pode mudar ou ficar indisponível. A demo roda em planos gratuitos de Vercel, Render e Neon, que podem dormir sem uso, demorar para acordar e impor limites próprios. Por isso, não garanto disponibilidade contínua, velocidade, atualização em tempo real nem permanência de qualquer funcionalidade.",
      "Dados exibidos podem estar em cache e ficar desatualizados por um tempo. Para decisões importantes, confira a informação direto no GitHub.",
    ],
  },
  {
    title: "7. Inteligência artificial",
    body: [
      "Os recursos de IA usam o Google Gemini quando você os aciona. As métricas são calculadas pelo Dev Dash e a IA interpreta o contexto calculado junto da sua pergunta. A resposta pode conter erros, omissões e interpretações fracas. Ela é apoio de leitura, não é auditoria, não é parecer profissional e não substitui a sua conferência no GitHub.",
      "Não cole segredos, tokens, senhas ou dados pessoais sensíveis na pergunta para a IA. O tratamento desses dados está descrito na Política de Privacidade.",
    ],
  },
  {
    title: "8. Propriedade intelectual e não afiliação",
    body: [
      "O código e a identidade do Dev Dash pertencem a quem detém os direitos sobre eles, conforme a licença do repositório quando houver. Os dados, nomes, marcas e conteúdos do GitHub e dos perfis pesquisados pertencem aos respectivos donos.",
      "O Dev Dash é um projeto independente. Ele não é afiliado, patrocinado nem endossado pelo GitHub, pela Microsoft, pelo Google, pela Vercel, pelo Render ou pelo Neon.",
      "Ao escrever notas, metas, perguntas e outros textos no serviço, você mantém os seus direitos sobre esse conteúdo e me autoriza a armazenar e processar esse conteúdo só para operar as funcionalidades que você usa.",
    ],
  },
  {
    title: "9. Suspensão e encerramento",
    body: [
      "Posso limitar, suspender ou encerrar o acesso de uma conta que viole estes termos, abuse dos limites do serviço ou coloque a segurança de outras pessoas em risco. Quando for viável e não houver risco imediato, aviso o motivo pelo canal disponível.",
      "Também posso encerrar o projeto ou uma funcionalidade. Se isso acontecer, busco avisar na própria interface com antecedência razoável para você exportar os seus dados pela tela Conta enquanto a exportação estiver disponível.",
    ],
  },
  {
    title: "10. Responsabilidade",
    body: [
      "Eu mantenho o Dev Dash com cuidado razoável para um projeto pessoal gratuito, mas o serviço é oferecido no estado em que se encontra. Não garanto que ele esteja livre de erros, que os dados estejam sempre atualizados ou que a IA acerte.",
      "Nada nestes termos exclui responsabilidade que a lei brasileira não permite excluir, nem limita direitos que você tenha como titular de dados pessoais ou como consumidor quando essa relação se aplicar.",
    ],
  },
  {
    title: "11. Alterações dos termos",
    body: [
      "Posso atualizar estes termos quando o produto mudar. Cada versão tem data própria nesta página e a versão vigente é a publicada aqui. Mudança relevante aparece nesta página e, quando fizer sentido, na tela Conta para novo aceite. Se você não concordar com a nova versão, pode parar de usar o serviço e excluir a conta.",
    ],
  },
  {
    title: "12. Lei aplicável e contato",
    body: [
      "Estes termos seguem a lei brasileira, incluindo a Lei Geral de Proteção de Dados Pessoais, a Lei nº 13.709/2018. Eventual disputa segue o foro competente conforme a legislação aplicável ao caso.",
      "Para falar comigo sobre estes termos ou sobre privacidade, escreva para Dev.g.leao@gmail.com.",
    ],
  },
];

function LegalDocument({ title, intro, sections, otherPath, otherLabel }) {
  return (
    <article className="stack legal-doc">
      <header className="glass card legal-head">
        <h2>{title}</h2>
        <p className="muted">
          Versão {LEGAL_VERSION}, atualizada em {LEGAL_UPDATED_LABEL}. Responsável: Gustavo Leão Mota.
          Contato: <a href={`mailto:${LEGAL_CONTACT_EMAIL}`}>{LEGAL_CONTACT_EMAIL}</a>
        </p>
        <p>{intro}</p>
        <p className="legal-links">
          <Link to="/privacidade">Política de Privacidade</Link>
          <Link to="/termos">Termos de Uso</Link>
          <Link to={otherPath}>{otherLabel}</Link>
        </p>
      </header>
      {sections.map((section) => (
        <section className="glass card legal-section" key={section.title}>
          <h3>{section.title}</h3>
          {(section.body || []).map((paragraph) => (
            <p key={paragraph}>{paragraph}</p>
          ))}
          {section.list && (
            <ul>
              {section.list.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          )}
          {(section.after || []).map((paragraph) => (
            <p key={paragraph}>{paragraph}</p>
          ))}
        </section>
      ))}
    </article>
  );
}

export function Privacy() {
  return (
    <LegalDocument
      title="Política de Privacidade"
      intro="Esta página explica quais dados o Dev Dash trata, para que eles servem, com quem eles são compartilhados para o serviço funcionar, por quanto tempo ficam guardados e como você exerce os seus direitos."
      sections={PRIVACY_SECTIONS}
      otherPath="/settings"
      otherLabel="Conta e privacidade"
    />
  );
}

export function Terms() {
  return (
    <LegalDocument
      title="Termos de Uso"
      intro="Esta página explica as regras de uso do Dev Dash, os limites de um projeto pessoal gratuito que depende da API do GitHub e o que esperar dos recursos de IA."
      sections={TERMS_SECTIONS}
      otherPath="/settings"
      otherLabel="Conta e privacidade"
    />
  );
}
