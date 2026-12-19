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
      'Pedido aberto como atraso, mas que está no prazo quando se contam só os dias úteis. É encerrado em lote e não entra na fila.',
  },
  envioSimulado: {
    nome: 'Envio automático (simulado)',
    texto:
      'Uma regra do código prepara a mensagem de ações que não precisam de aprovação e a marca como enviada, sem ninguém clicar. Nesta demonstração, nada sai de verdade.',
  },
  automacao: {
    nome: 'Automação (simulada)',
    texto:
      'O que o agente faz sem ninguém clicar: as mensagens e os reenvios e refações que passam nas regras. Nesta demonstração, nada sai de verdade.',
  },
  liberado: {
    nome: 'Automático',
    texto:
      'Reenvio ou refação que passa nas regras do agente, como o limite por ação, e sai automaticamente, sem o aval de uma pessoa. É simulado. Reembolso nunca entra.',
  },
  tetoPorDia: {
    nome: 'Teto por dia',
    texto: 'Soma máxima, em um dia, do que o agente gasta automaticamente. O que não cabe fica para o dia seguinte.',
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
      'Dias de trabalho para o time dar conta do que depende dele, com 150 pedidos por dia. Os alarmes falsos não contam, nem o que o agente faz ou acompanha sozinho.',
  },
  tratativa: {
    nome: 'Tratativa',
    texto:
      'A ação feita para resolver a exceção de um pedido, pelo time ou pelo agente sozinho (simulado). O time faz 150 por dia.',
  },
  precisaAprovacao: {
    nome: 'Precisa de aprovação',
    texto:
      'Reembolso sempre precisa do aval de uma pessoa. Reenvio e refação também, menos os que passam nas regras do agente e saem sozinhos (simulado). Aqui a aprovação fica só neste navegador e não executa nada.',
  },
  regraOuIa: {
    nome: 'Decisão por regra ou por IA',
    texto:
      'Regra é um cálculo fixo no código. IA é o agente que investiga pedidos por conta própria, em lote, e escolhe entre as opções calculadas. A ordem da fila segue a regra.',
  },
  causaProcesso: {
    nome: 'Causa de processo ou caso a caso',
    texto:
      'Causa de processo é uma origem comum a muitos casos, que pede mudar o jeito de trabalhar. Caso a caso é quando os dados não apontam uma origem única.',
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
  aprovarAssumir: {
    nome: 'Aprovar ou assumir',
    texto:
      'Aprovar: a ação gasta dinheiro e as regras não deixam que saia sozinha. Assumir: não precisa de aval, mas o caso é do time.',
  },
  porQue: {
    nome: 'Por que está na lista de hoje',
    texto:
      'Atraso longo: vaga reservada para pedidos não entregues com mais de 10 dias úteis de atraso. Maior valor: maior valor recuperável (a perda que a ação deve evitar, sem o custo dela), e não maior valor em risco.',
  },
  revisaoIa: {
    nome: 'Revisão da IA',
    texto:
      'O agente de IA confere a ação escolhida pela regra e diz se concorda ou discorda. O traço quer dizer que ele ainda não passou pelo caso.',
  },
  briefing: {
    nome: 'Briefing',
    texto:
      'Resumo pronto quando a página abre, sem ninguém pedir. Os números são calculados pelo código; a frase de destaque pode ser escrita pela IA e conferida pelo código.',
  },
  acompanhamento: {
    nome: 'Casos que o agente conduz',
    texto:
      'Casos de mensagem: o agente envia, lê a resposta e decide o próximo passo até fechar. Se a carga foi extraviada e as regras deixam, ele reenvia sozinho.',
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
    nome: 'Leitura: IA ou regra',
    texto:
      'Agente de IA: a IA interpretou pelo menos uma resposta do caso. Regra: nenhuma resposta passou pela IA; o caso andou só por regra do código, como no prazo vencido. Nos dois, quem decide o passo é o código.',
  },
} satisfies Record<string, { nome: string; texto: string }>

export type TermoId = keyof typeof GLOSSARIO
