// Explicações curtas dos termos da tela, todas num lugar. Seguem docs/api.md e o código do back.

export const GLOSSARIO = {
  valorEmRisco: {
    nome: 'Valor em risco',
    texto:
      'Perda esperada se ninguém tratar o pedido: reembolso ou venda perdida, reenvio, atendimento e compras futuras do cliente. É uma estimativa.',
  },
  valorRecuperavel: {
    nome: 'Valor recuperável',
    texto:
      'Parte do valor em risco que a ação deve evitar, já sem o custo dela. É uma estimativa e fica negativo quando a ação custa mais do que evita.',
  },
  custoAcao: {
    nome: 'Custo da ação',
    texto:
      'O que a empresa gasta para agir, como um reenvio, um reembolso ou um contato de atendimento. É pago mesmo se a ação não funcionar.',
  },
  alarmeFalso: {
    nome: 'Alarme falso',
    texto:
      'Pedido aberto como atraso, mas que está no prazo quando se contam só os dias úteis. Só sai da fila depois que o agente confirma; até lá, conta como caso em aberto.',
  },
  envioSimulado: {
    nome: 'Mensagem automática (simulada)',
    texto:
      'Mensagem que a IA escreveu e as travas não barraram, contada como enviada. O que o agente já executou aparece caso a caso. Nada chega de verdade ao destinatário.',
  },
  automacao: {
    nome: 'Automação (simulada)',
    texto:
      'O que dispensa o clique de uma pessoa: as ações que o agente de IA escolhe e que nenhuma verificação de segurança barra. Nesta demonstração, nada chega de verdade a ninguém.',
  },
  liberado: {
    nome: 'Passou nas travas',
    texto:
      'Ação que a IA escolheu e que nenhuma verificação de segurança barrou, como o limite de valor por ação: dispensa o aval de uma pessoa. Vale para mensagem, reenvio, refação e reembolso, com envio simulado.',
  },
  tetoPorDia: {
    nome: 'Teto por dia',
    texto:
      'Soma máxima que pode sair em um dia sem aprovação. O que não cabe fica para o dia seguinte.',
  },
  ordemChegada: {
    nome: 'Ordem de chegada',
    texto: 'Tratar primeiro a exceção aberta há mais tempo, sem olhar valor. É a base de comparação da nossa fila.',
  },
  cenarios: {
    nome: 'Cenários e premissas',
    texto:
      'Premissas são os números que entram na conta, como a chance de a ação funcionar. Cada cenário troca algumas delas para mostrar quanto o resultado muda.',
  },
  diasDeFila: {
    nome: 'Dias de fila',
    texto:
      'Dias de trabalho para o time dar conta do que depende dele, com 150 pedidos por dia. Não contam os alarmes falsos que o agente já confirmou, nem o que a IA passou nas travas ou está em acompanhamento. Os casos que aguardam o agente contam.',
  },
  tratativa: {
    nome: 'Tratativa',
    texto:
      'A ação feita para resolver a exceção de um pedido, pelo time ou de forma automática (simulada). O time faz 150 por dia.',
  },
  precisaAprovacao: {
    nome: 'Precisa de aprovação',
    texto:
      'Reenvio, refação e reembolso precisam do aval de uma pessoa quando uma trava barra ou o caso ainda aguarda o agente. Aqui a aprovação fica só neste navegador e não executa nada.',
  },
  regraOuIa: {
    nome: 'Decisão por regra ou pelo agente',
    texto:
      'Regra é um cálculo fixo no código, que também impõe as travas. A IA decide a ação: escreve uma política para cada grupo de casos e analisa um a um os que vão para uma pessoa. A regra serve só de comparação e não decide no lugar dela. Caso sem decisão da IA aguarda o agente.',
  },
  faixaAtraso: {
    nome: 'Faixa de atraso',
    texto:
      'Grupo pelo atraso em dias úteis: sem atraso, 1 a 2, 3 a 5, 6 a 10 ou mais de 10. Em pedido entregue, conta até a entrega.',
  },
  diaUtil: {
    nome: 'Dia útil',
    texto: 'De segunda a sexta, sem feriados. O atraso é contado assim, e não em dias corridos.',
  },
  reservaAtraso: {
    nome: 'Reserva para atrasos longos',
    texto:
      'Até 30 das 150 tratativas do dia ficam para pedidos não entregues com mais de 10 dias úteis de atraso, mesmo que recuperem pouco. Pagamento pendente não entra.',
  },
  aprovarTratar: {
    nome: 'Aprovar ou tratar',
    texto:
      'Aprovar: a ação gasta dinheiro e ela não passou nas travas ou ainda aguarda o agente. Tratar: não precisa de aval, e o caso é obrigatoriamente do time.',
  },
  esforco: {
    nome: 'Esforço para resolver',
    texto:
      'Quanto trabalho o caso dá, segundo a IA. Os simples vêm antes na fila, e o valor recuperável desempata. O asterisco marca estimativa do código, em análises antigas.',
  },
  porQue: {
    nome: 'Motivo da permanência na lista',
    texto:
      'Atraso longo: o caso ocupa uma das vagas reservadas a pedidos ainda não entregues, com mais de 10 dias úteis de atraso. Plano do agente: o caso entrou pela divisão de vagas que a IA montou para hoje. Maior valor: o caso está na lista porque, entre os de mesmo esforço, é um dos que mais dinheiro recuperam com a ação (já descontado o custo dela).',
  },
  analiseIa: {
    nome: 'Análise da IA',
    texto:
      'O agente de IA decide a ação, pela política do grupo ou numa análise só do caso; o código confere com travas, como limites de valor. “Passou nas travas”: nada barrou. “Precisa de você”: algo barrou. O que passa fica como envio simulado: nada chega a ninguém. A decisão da IA vale na fila, na ordem e nos totais, mesmo quando é diferente da regra. Sem decisão da IA, o caso aguarda o agente.',
  },
  execucao: {
    nome: 'Reenvios, refações e reembolsos feitos pelo agente',
    texto:
      'Só as ações que gastam dinheiro e que o agente de IA já executou hoje. O envio é simulado ou de teste. Mensagens, acompanhamentos e alarmes falsos encerrados ficam de fora: a lista completa está em “Exceções tratadas”.',
  },
  briefing: {
    nome: 'Briefing',
    texto:
      'Resumo pronto quando a página abre, sem ninguém pedir. Os números são calculados pelo código; a frase de destaque pode ser escrita pela IA e conferida pelo código.',
  },
  acompanhamento: {
    nome: 'Casos em acompanhamento',
    texto:
      'Casos de mensagem acompanhados até fechar. A IA decide o primeiro envio; na simulação, a regra decide o próximo passo, e a IA lê as respostas. Se a carga foi extraviada e as regras deixam, o reenvio é liberado.',
  },
  simulacao: {
    nome: 'Simulação',
    texto:
      'As respostas de clientes e transportadoras são inventadas para mostrar o ciclo completo. O resultado é sempre o mesmo e não é a operação real.',
  },
  resolvido: {
    nome: 'Caso resolvido',
    texto: 'Só conta quando a simulação confirma o efeito. Mandar a mensagem ou encerrar o caso não basta.',
  },
  leituras: {
    nome: 'Leitura das respostas',
    texto: 'Cada resposta é interpretada com a leitura da IA ou só por regra, como no silêncio e no prazo vencido.',
  },
  leituraDoCaso: {
    nome: 'Simulação e leitura',
    texto:
      'Situação do caso no último dia simulado. “Resposta lida pela IA”: a IA interpretou pelo menos uma resposta. “Andou só por regra”: nenhuma resposta passou pela IA. Nos dois, quem decide o passo é o código.',
  },
} satisfies Record<string, { nome: string; texto: string }>

export type TermoId = keyof typeof GLOSSARIO
