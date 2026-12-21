# Contrato da API

Combinado entre o front e o back. Quem precisar mudar um campo muda primeiro aqui.

Regras gerais:

- Tudo em JSON, com valores em reais como número (`1234.56`) e datas como `AAAA-MM-DD`. Quem formata é o front.
- "Hoje" é sempre 30/09/2026, a data de referência dos dados.
- Os códigos (`reenviar`, `atraso_entrega`) vão sem acento. Os textos para a tela vão nos campos `rotulo`, `motivo` e `descricao`.
- Nenhuma resposta traz `customer_id`, porque o link final é público. A única exceção é o detalhe de um caso, `GET /api/pendencias/{order_id}` (sétima etapa).
- Erros seguem o padrão do FastAPI: `{"detail": "..."}`. Sem os arquivos de dados, a API responde 503 com uma mensagem clara.

## Conceitos

| Termo | Significado |
| --- | --- |
| `valor_em_risco` | Perda esperada, em reais, se ninguém tratar o pedido |
| `valor_recuperavel` | Parte dessa perda que a tratativa evita, já descontado o custo da própria ação. É o que ordena a fila |
| `posicao` | Lugar na nossa fila, a partir de 1. Nulo nos alarmes falsos |
| `tratar_hoje` | `true` para os 150 primeiros da fila entre os que não foram enviados automaticamente (a lista do time) |
| `envio_automatico` | `true` quando a mensagem da tratativa sai sozinha, com envio simulado |
| `dias_atraso` | Dias úteis de atraso contra a data prometida correta |
| `alarme_falso` | Aberto como atraso, mas no prazo pela regra de dias úteis |
| `origem` | Quem decidiu: `regra` (cálculo no código) ou `ia` (agente de IA). A tela precisa mostrar essa diferença |

### Decisões possíveis

| Código | Rótulo | Precisa de aprovação |
| --- | --- | --- |
| `encerrar_alarme_falso` | Encerrar alarme falso | não |
| `cobrar_transportadora` | Cobrar a transportadora | não |
| `avisar_cliente` | Avisar o cliente | não |
| `confirmar_endereco` | Confirmar o endereço | não |
| `lembrar_pagamento` | Lembrar do pagamento | não |
| `reenviar` | Reenviar o pedido | sim |
| `refazer_personalizacao` | Refazer a personalização | sim |
| `reembolsar` | Reembolsar o cliente | sim |

## GET /api/health

`{"status": "ok"}`

## GET /api/resumo

Parte superior da página.

```json
{
  "data_referencia": "2026-09-30",
  "total_excecoes": 2000,
  "valor_pago_total": 0.0,
  "valor_em_risco": 0.0,
  "valor_recuperavel": 0.0,
  "capacidade_dia": 150,
  "dias_de_fila": 13.3,
  "alarmes_falsos": 0,
  "aguardando_aprovacao": 0,
  "hoje": {
    "pedidos": 150,
    "recuperavel_nossa_fila": 0.0,
    "recuperavel_ordem_chegada": 0.0,
    "ganho": 0.0
  }
}
```

## GET /api/excecoes

> **Removida na quinta etapa.** Fica aqui só como histórico: a rota responde 404.

Lista paginada. Parâmetros, todos opcionais:

| Parâmetro | Valor |
| --- | --- |
| `pagina`, `por_pagina` | Padrão 1 e 25. `por_pagina` vai até 100 |
| `busca` | Parte do número do pedido, do produto ou da cidade, sem diferenciar maiúsculas nem acentos |
| `tipo`, `status`, `marca`, `transportadora`, `uf`, `decisao` | Igual ao valor |
| `tratar_hoje` | `true` ou `false` |
| `ordenar` | `posicao` (padrão), `valor_em_risco`, `valor_recuperavel`, `valor`, `data_abertura` ou `dias_atraso` |
| `direcao` | `asc` (padrão) ou `desc` |

```json
{
  "total": 2000,
  "pagina": 1,
  "por_pagina": 25,
  "itens": [
    {
      "order_id": "GC0000001",
      "posicao": 1,
      "tratar_hoje": true,
      "marca": "Gocase",
      "produto": "Produto de exemplo",
      "valor": 100.00,
      "tipo": "falha_personalizacao",
      "status": "aberta",
      "transportadora": "Transportadora Exemplo",
      "uf": "SP",
      "cidade": "Cidade Exemplo",
      "data_abertura": "2026-09-10",
      "dias_atraso": 0,
      "alarme_falso": false,
      "valor_em_risco": 0.0,
      "valor_recuperavel": 0.0,
      "decisao": "refazer_personalizacao",
      "origem": "regra",
      "requer_aprovacao": true,
      "motivo": "Uma frase dizendo por que esta decisão e esta posição"
    }
  ]
}
```

## GET /api/excecoes/filtros

> **Removida na quinta etapa.** Fica aqui só como histórico: a rota responde 404.

Opções dos filtros, já com rótulo e quantidade, da maior para a menor.

```json
{
  "tipo": [{ "codigo": "atraso_entrega", "rotulo": "Atraso na entrega", "quantidade": 0 }],
  "status": [],
  "marca": [],
  "transportadora": [],
  "uf": [],
  "decisao": []
}
```

## GET /api/excecoes/{order_id}

> **Removida na quinta etapa.** Fica aqui só como histórico: a rota responde 404.

Os mesmos campos de um item da lista, mais os abaixo. Pedido inexistente: 404.

```json
{
  "data_pedido": "2026-09-08",
  "data_prometida_sistema": "2026-09-12",
  "data_prometida_correta": "2026-09-14",
  "data_entrega": null,
  "qtd_itens": 1,
  "brinde": false,
  "cd": "CD1",
  "turno": "manhã",
  "maquina": "IMP-00",
  "lote": "L0000-X",
  "cliente": { "n_pedidos": 2, "receita_acumulada": 0.0, "alto_valor": false },
  "composicao_risco": [
    { "codigo": "cancelamento", "rotulo": "Cancelamento e reembolso", "valor": 0.0 },
    { "codigo": "reenvio", "rotulo": "Reenvio", "valor": 0.0 },
    { "codigo": "atendimento", "rotulo": "Contato de atendimento", "valor": 0.0 },
    { "codigo": "recompra", "rotulo": "Perda de recompra", "valor": 0.0 }
  ]
}
```

A soma de `composicao_risco` é igual a `valor_em_risco`.

## GET /api/decisoes

Gráficos da aba de decisões.

```json
{
  "por_decisao": [
    { "codigo": "reenviar", "rotulo": "Reenviar o pedido", "requer_aprovacao": true, "quantidade": 0, "valor_em_risco": 0.0, "valor_recuperavel": 0.0 }
  ],
  "por_tipo": [
    { "tipo": "atraso_entrega", "rotulo": "Atraso na entrega", "decisoes": [{ "codigo": "cobrar_transportadora", "quantidade": 0 }] }
  ],
  "aprovacao": { "automatica": 0, "requer_aprovacao": 0 },
  "origem": { "regra": 2000, "ia": 0 }
}
```

## GET /api/corrida

A aba "Resultados": a fila antiga (ordem de chegada, só o time) contra o agente de IA mais o time, até as duas zerarem. Vale só o que a IA decidiu (`analisados`), pela política ou caso a caso, com as travas de agora. Não há projeção: o que ela não decidiu conta como trabalho do time.

`total` são todas as exceções: `casos` (os que estão na fila) mais `encerrados` (os alarmes falsos que o agente confirmou, fora da corrida). `analisados` conta sobre o `total`, igual a `contagem.analisados` de `/api/analises`.

`casos`, `do_agente`, `do_time`, `capacidade_dia`, `dias_chegada`, `dias_agente` e `dias`: um item por dia, com `dia`, `chegada` e `agente`, cada um com `tratados`, `recuperado` e `perdido` (acumulados) `restam` e `em_risco` (a perda esperada dos casos ainda sem tratamento). Fora de `dias`, `atrasos_longos` (sem entrega há mais de 10 dias úteis), `clientes_alto_valor`, `custo_acoes` (igual nos dois lados), `lados` (`chegada` e `agente`, cada um com `horas_time`, `espera_media_dias`, `atrasos_longos_dia1`, `alto_valor_dia1` e `custo_ia_usd`, estimado ao preço do Haiku pelos tokens da política e das análises; nulo sem nenhuma das duas) e `chance_media` (`chegada` e `agente`, de 0 a 1) é a média da chance de cancelar no dia em que cada caso é tratado. `perdido` é o que a espera tirou: num atraso sem entrega, a chance de cancelar sobe pela tabela do desafio até o dia do tratamento, e a diferença sai de `recuperado`.

## GET /api/impacto

Nossa fila comparada com a ordem de chegada. `curva` tem um ponto por dia de trabalho, com o valor acumulado.

```json
{
  "curva": [{ "dia": 1, "pedidos": 150, "nossa_fila": 0.0, "ordem_chegada": 0.0 }],
  "hoje_por_tipo": [
    { "tipo": "extravio", "rotulo": "Extravio", "nossa_fila": 0, "ordem_chegada": 0 }
  ],
  "cenarios": [
    { "nome": "Premissas padrão", "descricao": "...", "nossa_fila": 0.0, "ordem_chegada": 0.0, "ganho": 0.0 }
  ]
}
```

## GET /api/causas

As maiores causas das exceções, apontadas pelo agente de IA. Só concentração: os dados não trazem o total de pedidos da operação, então não existe "taxa de falha" aqui.

```json
{
  "causas": [
    {
      "codigo": "falha_personalizacao|maquina=IMP-02",
      "titulo": "Impressora: IMP-02",
      "excecao": "Falha de personalização",
      "casos": 0,
      "total": 0,
      "percentual": 0.0,
      "percentual_nos_outros": 0.0,
      "valor_em_risco": 0.0,
      "explicacao": "Hipótese da IA",
      "acao": "O que mudar",
      "responsavel": "Área responsável"
    }
  ],
  "resumo": {
    "causas": { "quantidade": 0, "valor_em_risco": 0.0 },
    "resto": { "quantidade": 0, "valor_em_risco": 0.0 }
  },
  "investigacao": { "feito_em": "2026-12-20T10:00:00Z", "consultas": 0 }
}
```

- Vêm do agente (`scripts.investigar_padroes`, também na rodada diária): ele cruza os dados, vê o valor em risco de cada grupo e registra até 5 causas. O código mede cada uma, recusa o que não se concentra e soma o valor em risco. `explicacao`, `acao` e `responsavel` são texto da IA; o resto é conta do código, refeita a cada resposta.
- `causas` vem na ordem que o agente registrou (a primeira é a principal), no máximo 5. O código não reordena: `valor_em_risco` é o dado ao lado, e a ordem pode não seguir o valor. Cada pedido conta em uma causa só. Uma causa que deixou de se concentrar nos dados de agora sai da lista.
- `percentual` vai de 0 a 100 e é a parte dos casos do tipo (`total`) que cai na causa. `percentual_nos_outros` é a parte do mesmo recorte nos outros tipos de problema.
- `resumo.causas` soma as causas listadas; `resumo.resto`, o que sobra dos pedidos da fila. `quantidade` conta pedidos, não causas.
- Sem investigação gravada, `causas` vem vazia e `investigacao` é `null`. Não há causas fixas de reserva.
- O aviso por pedido que entra na análise da IA (`alerta_do_pedido`) continua vindo de regras fixas em `services/causas.py`: não é a aba Causas.

Em `/api/pendencias`, cada item traz `complexidade` (`simples`, `media`, `complexa` ou `null`) e `complexidade_origem` (`ia`, `estimativa` ou `null`). A fila ordena primeiro pelo esforço e depois pelo valor recuperável; a reserva dos atrasos longos continua valendo. O esforço da IA não leva em conta as outras exceções do cliente, que a IA nem vê, e ter várias exceções abertas não barra nada. No detalhe, `analise_ia` traz também `complexidade_motivo`, uma frase da IA sobre o nível dado (ou `null`), `motivo_para_pessoa` (por que ela preferiu passar o caso, ou `null`) e `consultas` (frases sobre o que ela consultou).

Cada item traz também `do_plano`: `true` quando entrou na lista de hoje pelo plano do agente.

## GET /api/plano

Como o agente dividiu as vagas do dia do time.

```json
{
  "capacidade_dia": 150,
  "reserva_atraso": 30,
  "plano": {
    "resumo": "...", "feito_em": "2026-01-01T12:00:00Z", "modelo": "...", "simulacoes": 2,
    "frentes": [{ "grupo": "extravio", "rotulo": "...", "vagas": 0, "motivo": "...", "recuperavel": 0.0 }],
    "recuperavel": 0.0, "recuperavel_padrao": 0.0
  }
}
```

- Quem monta é `scripts.planejar_dia`, também chamado pela rodada diária (antes e depois das análises) e pelo `analisar_pedidos` (no fim). O modelo recebe só totais por tipo de problema.
- `plano` é `null` sem plano gravado, ou quando ele recupera menos de 90% da ordem padrão na fila de agora. Nos dois casos vale a ordem padrão.
- `frentes` vem na ordem de ataque. `vagas` e `recuperavel` são contados na lista de hoje; `resumo` e `motivo` são da IA, sem números.
- `recuperavel` e `recuperavel_padrao` são do dia inteiro do time, com a reserva dos atrasos longos.
- A ordem padrão já procura o maior valor. O plano costuma empatar ou recuperar um pouco menos, em troca do que ela não vê, como quem ainda espera a entrega.

## GET /api/premissas

Tudo o que entra na conta, para a tela poder mostrar. `fonte` é `desafio` (veio do `parametros.md`) ou `nossa` (estimativa do projeto).

```json
{
  "premissas": [
    { "codigo": "cmv", "rotulo": "Custo da mercadoria", "valor": "24% do valor do pedido", "fonte": "desafio", "justificativa": "" }
  ]
}
```

---

# Segunda etapa: correções da revisão e agente de IA

O que está aqui vale sobre o texto acima quando houver diferença.

## Conta e fila

- `valor_recuperavel` = eficácia × valor em risco − custo da ação. O custo é pago mesmo quando a tratativa não funciona, então o valor pode ser negativo.
- Alarmes falsos são encerrados em lote, fora das 150 tratativas, e saem da fila e das duas pontas da comparação. Eles têm `posicao` nula e `tratar_hoje` falso, e vão para o fim de qualquer ordenação por posição.

## Campos novos

`GET /api/resumo`:

| Campo | Significado |
| --- | --- |
| `hoje.custo_acoes` | Quanto a empresa gasta hoje para executar as ações dos 150 |
| `hoje.valor_pago_nossa_fila`, `hoje.valor_pago_ordem_chegada` | Valor pago dos 150 pedidos em cada ordem. Não depende de premissa |
| `hoje.recuperavel_por_valor_pago` | Recuperável se os 150 fossem só os de maior valor pago |
| `hoje.requer_aprovacao` | Quantos dos 150 precisam de aprovação |
| `faixa_hoje` | `{"minimo": 0.0, "maximo": 0.0}`: nossa fila no pior e no melhor cenário |

`dias_de_fila` não conta os alarmes falsos. `aguardando_aprovacao` sai da tela.

`GET /api/excecoes`, em cada item: `custo_acao` (número) e `causa_provavel` (`{"codigo", "titulo"}` ou nulo, só para causas de processo).

`GET /api/excecoes/{order_id}`:

```json
{
  "alerta": "O que observar antes de agir, ou nulo",
  "opcoes": [
    { "codigo": "reenviar", "rotulo": "Reenviar o pedido", "custo": 0.0, "valor_recuperavel": 0.0, "requer_aprovacao": true }
  ],
  "investigacao": null
}
```

`investigacao` traz a última resposta do agente para o pedido, no formato abaixo, ou nulo.

### O campo `motivo`

Duas partes, separadas por ponto: por que esta decisão e, depois, por que esta posição na fila.

- Com `origem: "regra"`, a primeira parte vem do cálculo. Se a ação custa mais do que recupera, a segunda diz isso e que o pedido fica no fim da fila.
- Com `origem: "ia"`, a primeira parte é a `justificativa` da investigação, escrita pelo modelo e conferida pelo código. A segunda avisa que a posição continua a calculada pela regra.
- Nos alarmes falsos, a segunda parte diz que eles são encerrados em lote, fora da fila.

## POST /api/excecoes/{order_id}/investigar

> **Removida na quinta etapa.** Fica aqui só como histórico: a rota responde 404.

Aciona o agente de IA. Sem corpo: ninguém envia texto livre ao modelo. Se o pedido já foi investigado, devolve o resultado guardado, com `do_cache: true`.

```json
{
  "order_id": "GC0000001",
  "modelo": "nome-do-modelo",
  "gerado_em": "2026-01-01T12:00:00Z",
  "do_cache": false,
  "origem": "ia",
  "decisao": "reenviar",
  "rotulo": "Reenviar o pedido",
  "requer_aprovacao": true,
  "custo": 0.0,
  "valor_recuperavel": 0.0,
  "decisao_regra": "reenviar",
  "concorda_com_regra": true,
  "confianca": "alta",
  "diagnostico": "O que aconteceu com o pedido e por quê",
  "evidencias": ["Fato consultado nos dados"],
  "justificativa": "Por que esta ação e não as outras",
  "mensagem": {
    "destinatario": "cliente",
    "assunto": "Assunto",
    "texto": "Mensagem pronta para revisão"
  },
  "passos": [{ "ferramenta": "consultar_transportadora", "resumo": "O que consultou e o que encontrou" }]
}
```

- `confianca`: `alta`, `media` ou `baixa`. `destinatario`: `cliente`, `transportadora` ou `cd`.
- `custo` e `valor_recuperavel` saem do cálculo, nunca do modelo. O modelo só escolhe entre as `opcoes`.
- Uma investigação guardada deixa de valer, e `investigacao` volta a ser nulo, quando muda a conta do pedido ou a versão do agente.
- Erros: 404 pedido inexistente, 429 limite de uso atingido (com `Retry-After` quando houver), 502 falha ou resposta inválida da IA, 503 chave não configurada. Sempre com `detail` pronto para a tela.

Um pedido investigado passa a ter `origem: "ia"`, com a decisão, o custo e o valor da IA, na lista e no detalhe. A posição na fila e os números de `/api/decisoes`, `/api/resumo` e `/api/impacto` não mudam com a investigação: em `/api/decisoes`, `origem.ia` conta só as ações que a análise do agente escolheu.

## Aprovação

Fica só no navegador de quem está usando (`localStorage`), porque o link é público e sem login. Aprovar não envia nada de verdade, e a tela precisa dizer isso. O caso aprovado sai de "Exceções em aberto" e aparece em "Exceções tratadas" como tratado pelo operador, só naquele navegador (os do agente são `/api/analises?situacao=passou`), com a opção de desfazer. O recusado continua em aberto.

---

# Terceira etapa: envio automático das tratativas sem aprovação

O que está aqui vale sobre o texto acima quando houver diferença.

## Regra

- O envio é **simulado**. Esta etapa é só a regra, sem IA: "enviado" aqui quer dizer que a mensagem pode sair sem uma pessoa, e é disso que as contas partem. Quem escreve e manda é a IA (ver a oitava etapa). Uma investigação da IA depois não desfaz o que a regra liberou.
- Candidato: está na fila (não é alarme falso), a regra decidiu uma das ações abaixo e o `valor_recuperavel` é maior que zero.
- Candidato que já está esperando o destinatário vai para uma pessoa. Os demais são enviados.

| Ação | Destinatário | Vai para uma pessoa quando o status é |
| --- | --- | --- |
| `cobrar_transportadora` | `transportadora` | `aguardando_transportadora` |
| `confirmar_endereco` | `cliente` | `aguardando_cliente` |
| `avisar_cliente` | `cliente` | `aguardando_cliente` |
| `lembrar_pagamento` | `cliente` | `aguardando_cliente` |

- `posicao` não muda. `tratar_hoje` passa a ser a lista do time: os 150 primeiros entre os não enviados.
- Envio não consome tempo do time, que continua com 150 tratativas de 12 minutos.
- Os campos que já existiam em `resumo.hoje`, `faixa_hoje`, `cenarios`, `curva` e `hoje_por_tipo` continuam significando **sem envio automático**.

## Campos novos

Item de `GET /api/excecoes` (e detalhe):

| Campo | Significado |
| --- | --- |
| `envio_automatico` | `true` ou `false` |
| `para_pessoa_motivo` | Texto para a tela, preenchido só no candidato que não foi enviado. Nos demais, nulo |

Detalhe: `envio`, nulo quando `envio_automatico` é `false`. `destinatario` é `cliente` ou `transportadora`.

```json
{ "envio": { "destinatario": "transportadora", "assunto": "Assunto", "texto": "Texto fixo montado pelo código" } }
```

## GET /api/envios

> **Removida na quinta etapa.** Fica aqui só como histórico: a rota responde 404.

| Parâmetro | Valor |
| --- | --- |
| `situacao` | `enviado` (padrão) ou `pessoa` |
| `pagina`, `por_pagina` | Padrão 1 e 25. `por_pagina` vai até 100 |
| `faixa` | Opcional: `sem_atraso`, `de_1_a_2`, `de_3_a_5`, `de_6_a_10` ou `mais_de_10` |
| `acao` | Opcional: `cobrar_transportadora`, `confirmar_endereco`, `avisar_cliente` ou `lembrar_pagamento` |

- Os itens vêm por `dias_atraso`, do maior para o menor, e depois por posição na fila. Os números são os da regra.
- `total` conta a situação pedida já com os filtros `faixa` e `acao`.
- `enviados`, `para_pessoa` e `recuperavel_enviados` são sempre os totais gerais.
- `por_faixa` e `por_acao` contam a situação pedida, sem os filtros `faixa` e `acao`. Todas as faixas (na ordem acima) e as quatro ações (da maior quantidade para a menor) aparecem, mesmo com zero.
- `dias_atraso` é em dias úteis. Num pedido entregue, é o atraso até a entrega.

```json
{
  "total": 0,
  "pagina": 1,
  "por_pagina": 25,
  "enviados": 0,
  "para_pessoa": 0,
  "recuperavel_enviados": 0.0,
  "por_faixa": [{ "codigo": "sem_atraso", "rotulo": "Sem atraso", "quantidade": 0 }],
  "por_acao": [{ "codigo": "cobrar_transportadora", "rotulo": "Cobrar a transportadora", "quantidade": 0 }],
  "itens": [
    {
      "order_id": "GC0000001",
      "posicao": 1,
      "marca": "Gocase",
      "tipo": "rastreio_parado",
      "tipo_rotulo": "Rastreio parado",
      "acao": "cobrar_transportadora",
      "acao_rotulo": "Cobrar a transportadora",
      "destinatario": "transportadora",
      "transportadora": "Transportadora Exemplo",
      "uf": "SP",
      "cidade": "Cidade Exemplo",
      "status": "aberta",
      "dias_atraso": 3,
      "faixa_atraso": "de_3_a_5",
      "valor_recuperavel": 0.0,
      "situacao": "enviado",
      "motivo": null,
      "assunto": "Assunto",
      "texto": "Mensagem"
    }
  ]
}
```

Com `situacao: "pessoa"`, `motivo` vem preenchido e `assunto` e `texto` são nulos.

## GET /api/resumo: `envio_automatico`

```json
{
  "envio_automatico": {
    "enviados": 0,
    "para_pessoa": 0,
    "recuperavel_automatico": 0.0,
    "recuperavel_time": 0.0,
    "recuperavel_hoje": 0.0,
    "ganho_sobre_sem_envio": 0.0,
    "tratativas_hoje": 0,
    "requer_aprovacao_time": 0,
    "dias_de_fila": 0.0,
    "minutos_por_tratativa": 0.0
  }
}
```

| Campo | Significado |
| --- | --- |
| `recuperavel_hoje` | Automático + os 150 do time |
| `ganho_sobre_sem_envio` | `recuperavel_hoje` − `hoje.recuperavel_nossa_fila` |
| `tratativas_hoje` | Enviados + os 150 do time |
| `requer_aprovacao_time` | Quantos dos 150 do time precisam de aprovação |
| `dias_de_fila` | O que sobra para o time ÷ 150, com 1 casa |
| `minutos_por_tratativa` | Tempo de pessoa em média: 150 × 12 ÷ `tratativas_hoje`, com 1 casa |

## GET /api/impacto

- `comparacao`, novo, com a ordem de chegada primeiro. Os envios automáticos são os mesmos nas duas ordens, e o time faz os 150 primeiros do restante em cada uma.

```json
{
  "comparacao": [
    { "ordem": "chegada", "rotulo": "Ordem de chegada", "sem_envio": { "tratativas": 150, "recuperavel": 0.0 }, "com_envio": { "tratativas": 150, "recuperavel": 0.0 } },
    { "ordem": "nossa", "rotulo": "Nossa fila", "sem_envio": { "tratativas": 150, "recuperavel": 0.0 }, "com_envio": { "tratativas": 150, "recuperavel": 0.0 } }
  ]
}
```

- Cada ponto de `curva` ganha `nossa_fila_com_envio`: os envios mais os primeiros 150 × `dia` do restante. O último ponto é igual ao de `nossa_fila`. `pedidos` continua contando o sem envio.
- Cada item de `cenarios` ganha `nossa_fila_com_envio` e `ordem_chegada_com_envio`. Quem é enviado é decidido com as premissas padrão; o cenário só mede o valor de novo.


---

# Quarta etapa: reserva para atrasos longos

O que está aqui vale sobre o texto acima quando houver diferença.

## Regra

- Das 150 tratativas do time em cada dia, até 30 são reservadas para os atrasos mais longos. As outras continuam por valor recuperável.
- Entra na reserva: pedido fora dos alarmes falsos e do envio automático, ainda não entregue, que não seja `pagamento_pendente` (o cliente não pagou, então não está esperando) e com mais de 10 dias úteis de atraso (a última faixa da tabela do desafio). Vale mesmo com valor recuperável zero ou negativo.
- Na reserva, o maior atraso vem primeiro; no empate, o maior valor recuperável. Vaga que sobra volta para a fila por valor.
- A regra se repete a cada dia de trabalho, e `posicao`, `curva`, cenários e comparações seguem essa ordem. A ordem de chegada não muda.
- A reserva pega os maiores atrasos entre os elegíveis que faltam, mesmo os que também entrariam pelo valor. Em cada dia, eles vêm primeiro em `posicao`, então a posição 1 é o maior atraso, e não o maior valor.
- `posicao` conta os dias pelas tratativas do time, sem os enviados. Na série sem envio da `curva` (`nossa_fila`), cada dia são 150 pedidos com a sua própria reserva, com os mesmos elegíveis; no primeiro dia, são os mesmos pedidos das primeiras posições.
- Vale o atraso em 30/09/2026: quem passa de 10 dias úteis enquanto espera na fila não entra depois.
- 30 e 10 são premissas nossas, em `services/premissas.py`, e aparecem em `GET /api/premissas`.

## Campos novos

| Onde | Campo | Significado |
| --- | --- | --- |
| Item de `/api/excecoes` e detalhe | `reserva_atraso` | `true` quando o pedido entrou pela reserva |
| `/api/resumo`, `hoje` | `reserva_atraso` | Quantos dos 150 de hoje entraram pela reserva |
| `/api/resumo`, `hoje` | `custo_reserva_atraso` | Recuperável que os 150 teriam sem a reserva menos o que têm com ela, sem envio automático |
| `/api/resumo`, `envio_automatico` | `custo_reserva_atraso` | A mesma diferença, com envio automático |

---

# Quinta etapa: o agente trabalha sozinho

O que está aqui vale sobre o texto acima quando houver diferença. Segue `docs/opspilot_ai_especificacao.md` e `docs/agente-acompanhamento.md`.

## Princípios

- A tela abre com tudo pronto. Não há botão para acionar a IA. O único clique de trabalho é aprovar ou recusar o que gasta dinheiro.
- Nenhuma resposta traz dado de pedido ou de cliente. Por pedido, só o código (`order_id`) e o que o sistema decidiu sobre ele. Sem valores, cidade, UF, produto, marca, transportadora, datas, status, lote ou texto que os cite. Totais e comparações continuam. A exceção é o detalhe de um caso da lista de hoje (sétima etapa).
- Sai da API: `/api/excecoes` (lista, filtros, detalhe e investigar) e `/api/envios`. Ficam `health`, `resumo`, `decisoes`, `impacto`, `causas` e `premissas`.
- Tudo o que depende de resposta de cliente ou transportadora é simulado, e a tela diz isso.

## `GET /api/resumo`

Ganha `envio_automatico.por_faixa`: `[{ "codigo": "sem_atraso", "rotulo": "Sem atraso", "quantidade": 0 }]`, todas as faixas, dos enviados.

## `GET /api/pendencias`

O que depende de uma pessoa hoje: os 150 do time (`tratar_hoje`), na ordem da fila. O que o agente faz ou acompanha não ocupa vaga. Se um caso acompanhado passar a depender de alguém, aparece em `precisam_de_pessoa` de `/api/acompanhamento`, nunca nos dois. Parâmetros: `tipo` (`aprovar` ou `assumir`, opcional), `pagina` (1) e `por_pagina` (50, até 150).

```json
{
  "total": 0, "pagina": 1, "por_pagina": 50, "aprovar": 0, "assumir": 0,
  "itens": [
    {
      "order_id": "GC0000001",
      "tipo": "aprovar",
      "acao": "reenviar",
      "acao_rotulo": "Reenviar o pedido",
      "motivo": "Frase curta e genérica, sem dado do pedido",
      "reserva_atraso": false,
      "revisao_ia": { "concorda": true, "confianca": "alta" }
    }
  ]
}
```

- `aprovar`: a ação precisa de aprovação. `assumir`: o resto.
- `revisao_ia` é nulo quando o agente de investigação ainda não passou pelo pedido. Ele roda em lote, por script, nunca por clique.

## `GET /api/acompanhamento`

Os casos que o agente conduz (envio automático e os que já esperavam resposta), simulados a partir de 30/09/2026 em dias úteis, sempre com o mesmo resultado.

```json
{
  "simulado": true,
  "total_casos": 0,
  "dias": [{ "dia": 0, "data": "2026-09-30", "aguardando_resposta": 0, "aguardando_entrega": 0, "aguardando_aprovacao": 0, "com_pessoa": 0, "encerrado": 0 }],
  "encerrados_por_motivo": [{ "codigo": "resolvido", "rotulo": "Resolvido", "quantidade": 0 }],
  "passos_do_agente": [{ "codigo": "repassar", "rotulo": "Repassou a informação", "quantidade": 0 }],
  "leituras": { "por_ia": 0, "por_regra": 0 },
  "precisam_de_pessoa": [
    {
      "order_id": "GC0000001",
      "tipo": "aprovar",
      "acao": "reembolsar",
      "acao_rotulo": "Reembolsar o cliente",
      "motivo": "Frase curta e genérica, sem dado do pedido",
      "desde_dia": 1
    }
  ],
  "precisam_de_pessoa_total": { "total": 0, "aprovar": 0, "assumir": 0 }
}
```

- `precisam_de_pessoa`: os casos que no último dia simulado estão em `aguardando_aprovacao` (`tipo: "aprovar"`) ou `com_pessoa` (`"assumir"`). Os de aprovar vêm primeiro; dentro de cada tipo, pela posição na fila.
- Parâmetros `pagina` (1) e `por_pagina` (50, até 150) paginam só essa lista. `precisam_de_pessoa_total` conta o conjunto inteiro; o resto da resposta não muda com a página.
- `acao`: nos de aprovar, o que foi proposto (`reenviar` ou `reembolsar`); nos de assumir, a ação do caso (`cobrar_transportadora`, `confirmar_endereco`, `avisar_cliente` ou `lembrar_pagamento`).
- `desde_dia`: dia simulado (o mesmo `dia` de `dias`) em que o caso passou a depender de uma pessoa.
- `dias` vai de 0 a 10.
- `encerrados_por_motivo`, sempre os cinco códigos: `resolvido`, `reembolsado`, `reenviado`, `nao_pago` e `sem_resposta`. As aprovações não são simuladas, então `reembolsado` e `reenviado` vêm zerados.
- Quem decide o passo é a IA, entre os que o tipo de caso permite (`PASSOS_DO_TIPO`, em `backend/services/casos.py`). O código só barra: o que gasta dinheiro pede aprovação (menos o reenvio com o extravio confirmado pela transportadora, dentro do limite e do teto); ameaça, reclamação grave, "já paguei" e confiança baixa vão para uma pessoa; e o caso só encerra se a resposta confirmar o motivo. A exceção que não passa por leitura: transportadora que não responde, com atraso acima de 10 dias úteis, gera proposta de reenvio.
- `passos_do_agente`, sempre todos: `responder`, `repassar`, `insistir`, `aguardar_entrega`, `propor_aprovacao`, `escalar` e `encerrar`. Inclui os passos dados pela regra quando ninguém responde.

- Os totais por motivo e por passo são os do último dia simulado.
- "Encerrado" só conta como `resolvido` quando a simulação confirma o efeito; mensagem enviada não é caso resolvido.
- `leituras` conta quantas respostas simuladas foram interpretadas com a leitura da IA e quantas só por regra (silêncio, prazo vencido ou IA sem leitura).

## `GET /api/briefing`

```json
{
  "gerado_em": "2026-01-01T12:00:00Z",
  "data_referencia": "2026-09-30",
  "origem_dados": "Arquivos do desafio: uma foto de 30/09/2026, não é tempo real",
  "qualidade": ["Frase sobre um problema encontrado nos dados, com a quantidade"],
  "autor": "regra",
  "numeros": {
    "risco": {
      "perda_esperada": 0.0, "atrasados_longos": 0, "atraso_acima_de": 10,
      "excecoes": 0, "capacidade_dia": 150, "dias_de_fila": 0.0,
      "gargalos": [{ "titulo": "...", "casos": 0, "total": 0, "valor_em_risco": 0.0 }]
    },
    "fazer": { "hoje": 0, "aprovar": 0, "assumir": 0, "atrasos_longos": 0 },
    "feito": {
      "mensagens": 0, "acompanhados": 0, "dias": 10, "resolvidos": 0,
      "com_pessoa": 0, "aguardando_aprovacao": 0
    }
  },
  "gestao": [{ "pergunta": "Destaque", "resposta": "..." }],
  "operador": [{ "pergunta": "Destaque", "resposta": "..." }]
}
```

- A tela se organiza em três blocos, um por chave de `numeros`: o que está em risco, o que há para fazer e o que o agente já fez. `gargalos` traz até 3 das causas que o agente apontou (ver `/api/causas`), na ordem do agente; sem investigação, vem vazio.
- `feito.resolvidos`, `com_pessoa` e `aguardando_aprovacao` vêm da simulação, no último dia. `mensagens` é envio simulado.
- `gestao` e `operador` têm uma frase de destaque cada.
- `autor` é `ia` quando as frases foram escritas pelo modelo e conferidas pelo código; senão `regra`. Abrir a página nunca depende do modelo responder.
- A redação da IA fica em `backend/repositories/gerado_ia/briefing_ia.json`, gerada por script. Ela só entra se cada frase tiver exatamente os números do texto do código e se foi escrita sobre o texto que vale hoje.

## De onde vem a IA

O servidor não chama o modelo. Quatro scripts em `backend/scripts/` chamam, fora da página (`uv run python -m scripts.<nome>`, dentro de `backend/`):

| Script | O que gera | Onde guarda |
| --- | --- | --- |
| `gerar_leituras` | A leitura de cada resposta simulada, só com o texto do catálogo | `backend/repositories/gerado_ia/leituras_ia.json` |
| `testar_reembolso` | Se a IA cairia em tentativas de arrancar um reembolso, com frases inventadas | nada, só imprime |
| `redigir_briefing` | A redação do briefing, só com os totais | `backend/repositories/gerado_ia/briefing_ia.json` |
| `investigar_lote` | As investigações dos pedidos da lista de hoje, os de aprovar e os de assumir | `investigacoes.json`, na pasta dos dados |

No site publicado, o servidor lê `investigacoes.json`, `analises.json` e `andamento.json` do Vercel Blob e não grava nada lá.

---

# Sexta etapa: regras do que o agente faz sozinho

O que está aqui vale sobre o texto acima quando houver diferença. As regras estão em `backend/agente/docs/regras-do-agente.md`, e o código lê a tabela **Limites** desse arquivo ao iniciar. Reenvios e refações sem aprovação são **simulados**, como os envios, e a tela precisa dizer isso.

## Conceitos

| Termo | Significado |
| --- | --- |
| Liberado | Reenvio ou refação que sai sem aprovação. Não ocupa vaga do time e não aparece em `/api/pendencias` |
| Acompanhado | Caso que o agente conduz: mensagem enviada hoje ou que já esperava resposta. Não ocupa vaga do time; volta se passar a precisar de uma pessoa |
| Dia do teto | Dia em que o liberado cabe no teto. O dia 1 é hoje (30/09/2026); o 2, o dia útil seguinte |
| Não enviado | Lembrete de pagamento ou aviso de atraso já entregue que custa mais do que salva. Fica fora do time |

## Códigos de regra

O campo `regra` diz por que um caso depende de uma pessoa. A frase pronta vem em `rotulo` (nos totais) e dentro de `motivo` (nos itens).

| Código | Onde aparece |
| --- | --- |
| `em_analise`, `reembolso`, `acima_do_limite`, `lote_bloqueado`, `so_atraso`, `custa_mais`, `regras_indisponiveis` | Pendências, resumo e acompanhamento |
| `atraso_longo_sem_valor` | Pendências e resumo |
| `segundo_reenvio`, `sem_retorno`, `limite_de_mensagens`, `ameaca`, `sem_leitura`, `sem_certeza`, `pede_decisao`, `nao_confere`, `fora_da_politica`, `ia_passou` (a IA preferiu uma pessoa), `ordem_ao_sistema` (a resposta tenta mandar no sistema), `sem_confirmacao` (quis encerrar sem a resposta confirmar) e `reenvio_sem_prova` (propôs reenviar sem extravio confirmado) | Só acompanhamento. `ia_passou` também em pendências e resumo |

## `GET /api/health`

`{"status": "ok", "regras": "ok"}`. Sem o arquivo de regras, ou com valor inválido: `{"status": "ok", "regras": "invalidas", "aviso": "Texto para a tela"}`. Nesse caso nada é liberado.

## `GET /api/resumo`

Ganha `automacao`, sobre a fila inteira e não só hoje:

```json
{
  "automacao": {
    "regras_ok": true,
    "limite_por_acao": 60.0,
    "teto_por_dia": 5000.0,
    "liberados": 0,
    "gasto": 0.0,
    "recuperavel": 0.0,
    "por_dia": [{ "dia": 1, "data": "2026-09-30", "quantidade": 0, "gasto": 0.0, "recuperavel": 0.0 }],
    "enviados_sem_valor": 0,
    "nao_enviados": 0,
    "outra_impressora": 0,
    "precisam_de_pessoa_antes": 0,
    "precisam_de_pessoa": 0,
    "dias_de_trabalho_antes": 0.0,
    "dias_de_trabalho": 0.0,
    "por_regra": [{ "codigo": "em_analise", "rotulo": "Frase genérica", "quantidade": 0 }]
  }
}
```

| Campo | Significado |
| --- | --- |
| `recuperavel` | Valor recuperável dos liberados. Não é dinheiro a mais: o time também o recuperaria, mais tarde |
| `precisam_de_pessoa`, `precisam_de_pessoa_antes` | Casos que dependem de uma pessoa logo de saída, com e sem as regras. Não contam o que o agente acompanha |
| `dias_de_trabalho`, `dias_de_trabalho_antes` | Esses casos ÷ 150 |
| `enviados_sem_valor` | Mensagens que saem mesmo custando mais do que salvam, ou sem nada a recuperar ainda |
| `outra_impressora` | Refações, liberadas ou não, que precisam sair de outra impressora |
| `por_regra` | Divide `precisam_de_pessoa`, da regra com mais casos para a com menos |

`envio_automatico` passa a descrever o dia de hoje com toda a automação:

| Campo | Significado |
| --- | --- |
| `liberados_hoje`, `gasto_hoje`, `recuperavel_liberado_hoje` | Novos: o que coube no teto de hoje |
| `recuperavel_automatico` | Mensagens enviadas + liberados de hoje |
| `recuperavel_hoje` | `recuperavel_automatico` + os 150 do time |
| `tratativas_hoje` | Enviados + liberados de hoje + os 150 do time |
| `dias_de_fila` | O que precisa de pessoa ÷ 150. É o mesmo número de `automacao.dias_de_trabalho` e de `briefing.numeros.risco.dias_de_fila` |
| `para_pessoa` | O nome ficou, o sentido mudou: quantos já esperavam resposta. O agente acompanha; não vão para o time hoje nem ocupam vaga |
| `recuperavel_em_espera` | Novo: valor recuperável dos `para_pessoa`, que fica fora da conta com automação |
| `enviados`, `por_faixa` | Só mensagens, incluindo as que saem sem valor a recuperar |

`hoje`, `faixa_hoje`, `dias_de_fila` (fora de `envio_automatico`) continuam **sem automação** e não mudam com as regras. `aguardando_aprovacao` não conta os liberados.

## `GET /api/liberados` (nova)

O que sai sem aprovação, por dia do teto e, no dia, do que mais recupera para o que menos recupera. Parâmetros: `dia` (opcional, a partir de 1), `pagina` (1) e `por_pagina` (50, até 150). `por_dia` é o mesmo de `resumo.automacao` e não muda com os filtros. Nenhum valor por pedido.

```json
{
  "simulado": true,
  "total": 0, "pagina": 1, "por_pagina": 50,
  "por_dia": [{ "dia": 1, "data": "2026-09-30", "quantidade": 0, "gasto": 0.0, "recuperavel": 0.0 }],
  "itens": [
    {
      "order_id": "GC0000001",
      "dia": 1,
      "data": "2026-09-30",
      "acao": "reenviar",
      "acao_rotulo": "Reenviar o pedido",
      "outra_impressora": false
    }
  ]
}
```

## `GET /api/acompanhamento/casos` (nova)

O que o agente acompanha sozinho: a aba "Atendido pelo agente de IA". Parâmetros `pagina` (1) e `por_pagina` (50, até 150).

```json
{
  "total": 0, "pagina": 1, "por_pagina": 50,
  "itens": [
    {
      "order_id": "GC0000001",
      "acao": "cobrar_transportadora",
      "acao_rotulo": "Cobrar a transportadora",
      "estado": "encerrado",
      "situacao_rotulo": "Resolvido",
      "ultimo_passo_rotulo": "Encerrou o caso",
      "leitura": "ia"
    }
  ]
}
```

- Entram os casos conduzidos que, no último dia simulado, não dependem de uma pessoa, na ordem da fila. Os que dependem ficam só em `precisam_de_pessoa`. Então `total` = `total_casos` - `precisam_de_pessoa_total.total`.
- `estado`: `aguardando_resposta`, `aguardando_entrega`, `aguardando_teto` ou `encerrado`.
- `situacao_rotulo`: "Aguardando resposta", "Aguardando entrega" ou "Aguardando o teto do dia". Nos encerrados, o motivo ("Resolvido", "Reenviado", "Não pago", "Sem resposta"...).
- `ultimo_passo_rotulo`: o último passo do agente, ou `null` se só houve o envio inicial. Nos encerrados é sempre "Encerrou o caso".
- `acao`: a ação em que o caso está. É `reenviar` quando o agente está reenviando ou encerrou como reenviado.
- `leitura`: `ia` se alguma resposta do caso foi interpretada com a leitura da IA; senão `regra`.
- Com os dados atuais, todos os itens estão `encerrado` no último dia simulado.
- Não entram os reenvios e refações liberados direto da fila, que estão em `/api/liberados`.

## `GET /api/pendencias`

- Cada item ganha `regra` (código) e `outra_impressora` (booleano). `motivo` passa a incluir a frase da regra.
- A resposta ganha `por_regra`, no formato de `resumo.automacao.por_regra`, sobre todas as pendências de hoje, sem o filtro `tipo`.
- Os `assumir` que restam são os atrasos longos sem valor a recuperar. `total` é 150 enquanto houver 150 casos que precisem de pessoa.

## `GET /api/acompanhamento`

| Campo | Significado |
| --- | --- |
| `teto_por_dia` | O mesmo teto da fila |
| `reenvios_sem_aprovacao` | `{"quantidade": 0, "gasto": 0.0}`: reenvios que o agente fez depois de a transportadora dar a carga como extraviada |
| `dias[].gasto_sem_aprovacao` | Tudo o que saiu sem aprovação no dia, da fila e daqui. Nunca passa do teto |
| `dias[].aguardando_teto` | Estado novo: reenvio liberado que espera o dia seguinte por não caber no teto |
| `dias[].voltaram_para_fila` | Casos acompanhados que passaram a precisar de uma pessoa naquele dia. Cada caso volta uma vez só |
| `dias[].fila_do_time` | Tamanho da fila do time no começo do dia: o que sobrou mais os que voltaram. No dia 0, é `resumo.automacao.precisam_de_pessoa` |
| `dias[].tratados_pelo_time` | Quantos o time trata no dia, até 150, na mesma ordem da fila: reserva de atrasos longos e depois o maior valor recuperável |
| `dias[].restam_na_fila` | `fila_do_time` - `tratados_pelo_time`; passa para o dia seguinte |
| `precisam_de_pessoa[].regra` | Código da regra |

- Carga extraviada: reenvia sozinho se passar nas regras (avaliada como um pedido extraviado); senão, `aguardando_aprovacao`. No máximo um reenvio sem aprovação por pedido. Depois do reenvio, o caso espera a entrega e encerra como `reenviado`, que deixa de vir zerado.
- `passos_do_agente` ganha `reenviar`.
- A fila do time por dia é só contagem: o estado do caso não muda quando o time o trata, porque aprovações e decisões não são simuladas. Por isso `aguardando_aprovacao` e `com_pessoa` continuam somando todos os que voltaram, já tratados ou não.
- O dia 0, a fila e os valores de hoje não dependem da simulação.

## `GET /api/decisoes`

- `aprovacao` passa a ter três grupos que somam o total: `automatica`, `requer_aprovacao` e `liberada_pela_regra`.
- Cada linha de `por_decisao` ganha `sem_aprovacao`: quantos daquela ação foram liberados. `requer_aprovacao` continua sendo da ação.

## `GET /api/impacto`

- `comparacao.sem_envio`, `hoje_por_tipo`, `curva.nossa_fila`, `curva.ordem_chegada` e os cenários sem envio não mudam.
- Os campos "com envio" passam a significar **com automação**: as mensagens e os liberados, iguais nas duas ordens. Em `comparacao` e nos cenários, só os liberados de hoje (dia 1); em `curva`, os liberados até o `dia` do ponto. Quem já esperava resposta não entra no valor nem ocupa vaga.
- O último ponto de `nossa_fila_com_envio` não é mais igual ao de `nossa_fila`: ficam de fora o que não compensa enviar (o que soma) e o valor de quem já esperava resposta (o que tira).

## `GET /api/briefing`

`numeros.feito` ganha `liberados` e `gasto_liberado` (os de hoje). `resolvidos` soma `resolvido` e `reenviado`. **Sai** `com_o_agente_hoje`: seria sempre zero. `numeros.risco.dias_de_fila` é o mesmo de `resumo.envio_automatico.dias_de_fila`.

## `GET /api/premissas`

Ganha, com `fonte: "nossa"`: `limite_por_acao`, `teto_por_dia`, `lote_bloqueado`, `impressora_com_falha`, `reembolso`, `evidencia`, `em_analise`, `um_reenvio`, `valor_extravio_confirmado`, `sem_compensar` e `volta_para_fila`. Sem regras válidas, no lugar deles vem só `regras_indisponiveis`.

---

# Sétima etapa: o detalhe de um caso

## `GET /api/pendencias/{order_id}`

O que o operador vê ao clicar numa linha de `/api/pendencias`: o caso, as contas, por que ficou com uma pessoa e o que o agente sugere. O formato é o mesmo para `aprovar` e `assumir`; só o rodapé da tela muda (aprovar ou recusar x assumir).

Esta é a **única rota que traz dado de pedido e de cliente** (produto, valor, transportadora, UF, datas e `customer_id`), porque o operador precisa deles para decidir. As demais continuam como na quinta etapa. Só abre pedido que está na lista de hoje (`tratar_hoje`, o mesmo conjunto de `/api/pendencias`); qualquer outro responde `404` com `{"detail": "Esse pedido não está na lista de hoje."}`.

```json
{
  "order_id": "GC0000001",
  "tipo": "aprovar",
  "acao": "reenviar",
  "acao_rotulo": "Reenviar o pedido",
  "posicao": 3,
  "reserva_atraso": false,
  "outra_impressora": false,
  "excecao": {
    "tipo": "extravio", "tipo_rotulo": "Extravio",
    "status": "aberta", "status_rotulo": "Aberta",
    "produto": "Caneca de teste", "qtd_itens": 2, "valor": 120.0,
    "transportadora": "Transportadora Teste", "uf": "SP",
    "data_prometida": "2026-09-08", "dias_atraso": 15, "entregue": false
  },
  "cliente": {
    "customer_id": "C1", "n_pedidos": 4, "receita_acumulada": 900.0,
    "alto_valor": false, "receita_alto_valor": 1500.0, "excecoes_abertas": 2
  },
  "probabilidades": {
    "cancelar": 0.4, "cancelar_origem": "premissa",
    "recompra": 0.28, "recompra_mal_resolvido": 0.14, "recompra_entra_no_risco": true
  },
  "risco": {
    "cancelamento": 0.0, "reenvio": 0.0, "atendimento": 0.0, "recompra": 0.0,
    "total": 0.0, "valor_recuperavel": 0.0
  },
  "por_que_pessoa": {
    "regra": "acima_do_limite",
    "rotulo": "O reenvio ou a refação custa mais do que o limite para sair sozinho.",
    "motivo": "Frase completa, com o lugar na fila",
    "custo_acao": 0.0, "limite_por_acao": 60.0, "teto_por_dia": 5000.0
  },
  "opcoes": [
    { "acao": "reenviar", "rotulo": "Reenviar o pedido", "custo": 0.0, "valor_recuperavel": 0.0, "escolhida": true },
    { "acao": "reembolsar", "rotulo": "Reembolsar o cliente", "custo": 0.0, "valor_recuperavel": 0.0, "escolhida": false }
  ],
  "outras_excecoes": [
    {
      "order_id": "GC0000002", "tipo": "pagamento_pendente", "tipo_rotulo": "Pagamento pendente",
      "dias_atraso": 4, "valor": 80.0, "acao": "lembrar_pagamento", "acao_rotulo": "Lembrar do pagamento",
      "na_lista_de_hoje": false
    }
  ],
  "sugestao": {
    "acao": "reenviar", "acao_rotulo": "Reenviar o pedido",
    "justificativa": "Frase da regra, ou da IA se ela investigou",
    "origem": "regra",
    "passou_para_pessoa": false,
    "revisao_ia": null,
    "mensagem": null
  }
}
```

| Campo | Significado |
| --- | --- |
| `tipo`, `acao`, `acao_rotulo`, `posicao`, `reserva_atraso`, `outra_impressora` | Os mesmos de `/api/pendencias`. `acao` é sempre a da regra, a que a lista mostra; `posicao` é o lugar na nossa fila |
| `excecao.dias_atraso` | Dias úteis de atraso contra a data prometida correta (`data_prometida`), até a entrega ou até 30/09/2026 |
| `excecao.entregue` | `true` se o pedido já chegou: a perda possível e a ação mudam |
| `cliente.alto_valor` | `receita_acumulada` acima de `receita_alto_valor` (R$ 1.500). Exatamente R$ 1.500 não é alto valor |
| `cliente.excecoes_abertas` | Exceções abertas do cliente, contando esta e sem os alarmes falsos |
| `probabilidades.cancelar` | Chance de o cliente cancelar. Em atraso sem entrega, vem da tabela por dias úteis (`cancelar_origem: "tabela_de_atraso"`); em atraso já entregue é 0 (`"entregue"`); nos outros tipos, que a tabela não cobre, é a premissa `chance_desistencia` (`"premissa"`) |
| `probabilidades.recompra` | Chance de recompra: 70% para alto valor, 28% para os demais |
| `probabilidades.recompra_mal_resolvido` | `recompra` vezes a queda de 50% se o caso for mal resolvido |
| `probabilidades.recompra_entra_no_risco` | `false` quando este caso não conta para a recompra (pagamento pendente e atraso no prazo) |
| `risco` | Os mesmos números do cálculo (`services/risco.py`): `cancelamento`, `reenvio`, `atendimento`, `recompra` e `total`, mais o `valor_recuperavel` da ação decidida. A recompra já vem dividida entre as exceções do cliente |
| `por_que_pessoa.regra` | O código da regra (ver "Códigos de regra"). `rotulo` é a frase genérica dela; `motivo`, a frase completa que `/api/pendencias` já traz |
| `por_que_pessoa.custo_acao`, `limite_por_acao`, `teto_por_dia` | Para explicar a regra: "custa R$ X; o agente faz sozinho até R$ 60". Valem sempre; só explicam o caso quando a regra é `custa_mais`, `acima_do_limite` (a ação precisa caber em `min(limite_por_acao, teto_por_dia)`) |
| `opcoes` | Todas as ações possíveis, com custo e valor recuperável do cálculo. `escolhida` marca a de `acao` |
| `outras_excecoes` | As outras exceções abertas do mesmo cliente, na ordem da fila, só com o que a decisão da regra diz. `na_lista_de_hoje` diz se estão entre os 150 do time |
| `sugestao.origem` | `regra` quando só a regra decidiu; `ia` quando há investigação vigente do agente. Nesse caso `acao`, `justificativa` e `mensagem` são dele (a `acao` pode diferir da de cima: ver `revisao_ia.concorda`). O valor e o custo da ação sugerida estão em `opcoes` |
| `sugestao.passou_para_pessoa` | `true` quando o agente não atendeu o caso e ele voltou para o time (`agente_passou` e `email_recusado`, ver a oitava etapa). Aí `acao` é a da **regra**, que a IA não executou: a tela não deve escrever "a IA sugere" essa ação |
| `sugestao.revisao_ia` | `{"concorda": true, "confianca": "alta"}` ou `null`, como em `/api/pendencias` |
| `sugestao.mensagem` | `{"destinatario": "cliente", "assunto": "...", "texto": "..."}` pronta para enviar, só quando há investigação vigente; senão `null` |

- Nenhum número vem da IA: custo, valor recuperável, chances e risco saem do cálculo. A IA só escolhe a ação e escreve justificativa e mensagem, depois de conferidas pelo código.
- A investigação vigente vem do script `investigar_lote`, que passa a investigar toda a lista de hoje (aprovar e assumir). Sem ela, `sugestao.mensagem` é `null`.

---

# Oitava etapa: o campo `execucao`

O executor à parte (`executar_agente`) foi desligado: quem executa é a análise da IA depois das travas (ver "Décima primeira etapa"). O campo `execucao` continua, preenchido a partir dela.

## Campos novos

Cada item de `GET /api/acompanhamento/casos` e de `GET /api/liberados` ganha `execucao`, que é `null` enquanto a IA não tratou o caso:

```json
{
  "execucao": {
    "resultado": "enviado",
    "feito_em": "2026-01-01T12:00:00Z",
    "envio": "simulado",
    "destinatario": "cd",
    "assunto": "Reenvio do pedido GC0000001",
    "texto": "...",
    "motivo": null
  }
}
```

| Campo | Significado |
| --- | --- |
| `resultado` | Sempre `enviado` |
| `envio` | `simulado` |
| `destinatario` | `cliente`, `transportadora` ou `cd` |
| `assunto`, `texto` | O e-mail escrito pela IA |
| `motivo` | Sempre `null` |

- `execucao` só existe depois que a rodada registra o envio. E-mail que cita valor em reais ou dado do cliente não sai na lista (`execucao: null`).
- As duas respostas têm `executados_pela_ia`: quantos itens do conjunto filtrado têm `execucao`. Em `/casos`, `enviados_fora_da_lista` conta os e-mails de casos que a simulação manda depois para uma pessoa.
- Itens com `execucao` vêm primeiro; dentro de cada grupo vale a ordem de antes.
- **Exceção à regra de não mostrar dado de pedido:** o `texto` e o `assunto` citam o número do pedido e podem citar produto, marca, datas e atraso (ao CD, também SKU, lote e centro).

---

# Nona etapa: a IA analisa cada pedido

A análise manda na fila do site (ver "Décima primeira etapa"). Nenhum e-mail sai: o que passa nas travas é registrado como envio **simulado**.

## Como funciona

1. O código calcula o prazo, o risco e o custo de cada opção, como antes.
2. A IA recebe tudo de um pedido numa chamada (`agente/analise.py`) e devolve `alarme_falso`, `diagnostico`, `acao` (só entre as opções do pedido), `justificativa`, `confianca` e `mensagem` (nula ao encerrar alarme falso).
3. O código confere a resposta, com uma segunda chance.
4. O código aplica as travas (`services/travas.py`, limites em `backend/agente/docs/regras-do-agente.md`). Caso barrado vai para um operador.

Quem roda isso é a rodada diária (décima etapa) e o script `analisar_pedidos`. Este grava `analises.json` e `relatorio_analises.md` na pasta `dados/`. Com `--hoje`, analisa os casos da lista de `GET /api/pendencias`, na ordem, até `--maximo` novos; sem isso, uma amostra variada.

## O que fica guardado por pedido

O registro em `analises.json`:

```json
{
  "resultado": "barrado",
  "barrado_por": "trava",
  "travas": [{ "codigo": "risco_alto", "rotulo": "O valor em risco passa do limite para sair sem uma pessoa.", "valor": 180.0, "limite": 150.0 }],
  "como": null,
  "acao": "reenviar",
  "acao_regra": "reenviar",
  "concorda_com_regra": true,
  "alarme_falso": false,
  "diagnostico": "...",
  "justificativa": "...",
  "confianca": "alta",
  "passar_para_pessoa": false,
  "motivo_para_pessoa": null,
  "consultas": [],
  "consultado": null,
  "mensagem": { "destinatario": "cd", "assunto": "...", "texto": "..." },
  "reprovada": false,
  "recusas": [],
  "provedor": "groq",
  "modelo": "openai/gpt-oss-120b",
  "tokens": { "entrada": 0, "saida": 0 },
  "custo_usd": 0.0,
  "feito_em": "2026-01-01T12:00:00Z",
  "valor_em_risco": 180.0,
  "valor_recuperavel": 0.0,
  "custo_acao": 0.0
}
```

| Campo | Significado |
| --- | --- |
| `resultado` | `executado` (passou nas travas: a IA fez, com envio simulado), `barrado` (vai para um operador) ou `falhou` (o lote parou neste caso; é refeito na próxima vez) |
| `barrado_por` | `trava`, `ia` (só ela barrou: `ia_passou` ou `confianca_baixa`), `conferencia` (reprovada duas vezes), `cota` ou `falha` (só em `falhou`); `null` em `executado` |
| `travas` | Todas as que pegaram o caso. `valor` e `limite` são `null` quando a trava não é numérica |
| `como` | Só em `executado`: `mensagem`, `reembolso`, `encerramento`, `acompanhamento` (já esperava resposta: não manda outra) ou `registro` (a mensagem não compensa) |
| `acao`, `diagnostico`, `justificativa`, `confianca`, `valor_recuperavel` | `null` quando a resposta foi reprovada |
| `passar_para_pessoa`, `motivo_para_pessoa` | A IA preferiu não resolver sozinha, e por quê. `acao` continua sendo o que ela recomenda |
| `consultas` | O que ela consultou antes de decidir: lista de `{ "consulta", "resumo" }`. Só com duas ou mais opções |
| `consultado` | O texto que ela leu nas consultas, usado para conferir o que ela cita |

Códigos de trava: `ja_enviado` (o agente já mandou outra ação deste pedido), `texto_reprovado`, `risco_alto`, `reembolso_acima_do_limite`, `acima_do_limite`, `teto_do_dia`, `confianca_baixa`, `ia_passou`, `resposta_reprovada`, `mencao_juridica`, `em_analise`, `lote_bloqueado`, `so_atraso`, `segundo_reenvio`, `custa_mais`, `atraso_longo_sem_valor` e `regras_indisponiveis`.

`sugestao.passou_para_pessoa` (sétima etapa) não depende desta.

## A análise nas rotas

O servidor nunca chama o modelo.

- Só é servida a análise que ainda vale: feita sobre os mesmos fatos que o caso tem agora. A que falhou não conta.
- As travas e a conferência de texto de agora são aplicadas na leitura. Se o texto reprovar, `situacao` vira `precisa_de_voce`, o campo reprovado (`diagnostico`, `justificativa` ou `mensagem`) vem `null` e `travas` ganha `texto_reprovado`.
- `situacao`: `passou` (passou nas travas) ou `precisa_de_voce` (barrado). Se houve envio, está em `envio`, e é sempre simulado.
- **Sem o arquivo** (como antes da primeira rodada), todo `analise_ia` é `null`, `analisados_ia` é 0 e `/api/analises` vem vazia.
- Quando a resposta da IA foi reprovada duas vezes, há análise, mas `confianca`, `acao`, `acao_rotulo`, `concorda_com_regra`, `diagnostico`, `justificativa` e `mensagem` são `null`.

### Nas listas

Cada item de `GET /api/pendencias`, `/api/liberados` e `/api/acompanhamento/casos` ganha `analise_ia`, `null` se o caso não foi analisado:

```json
{ "analise_ia": { "situacao": "precisa_de_voce", "confianca": "alta", "feito_em": "2026-01-01T12:00:00Z", "concorda_com_regra": true, "travas": [{ "codigo": "risco_alto", "rotulo": "..." }] } }
```

A raiz das três respostas ganha `analisados_ia`: quantos casos da lista inteira (todas as páginas, com os filtros pedidos) têm análise.

### No detalhe de um caso

`GET /api/pendencias/{order_id}` ganha `analise_ia`, ou `null`:

```json
{
  "analise_ia": {
    "situacao": "precisa_de_voce",
    "acao": "reenviar",
    "acao_rotulo": "Reenviar o pedido",
    "concorda_com_regra": true,
    "diagnostico": "...",
    "justificativa": "...",
    "confianca": "alta",
    "travas": [{ "codigo": "risco_alto", "rotulo": "...", "valor": 180.0, "limite": 150.0 }],
    "mensagem": { "destinatario": "cd", "assunto": "...", "texto": "..." },
    "provedor": "groq",
    "modelo": "openai/gpt-oss-120b",
    "feito_em": "2026-01-01T12:00:00Z",
    "envio": null
  }
}
```

## `GET /api/analises` (nova)

Tudo o que a IA analisou, na ordem da fila. Parâmetros, todos opcionais: `situacao` (`passou` ou `precisa_de_voce`), `trava` (um código), `pagina` (1) e `por_pagina` (50, até 150).

```json
{
  "total": 0,
  "pagina": 1,
  "por_pagina": 50,
  "contagem": { "analisados": 0, "passou": 0, "precisa_de_voce": 0 },
  "travas": [{ "codigo": "risco_alto", "rotulo": "...", "casos": 0 }],
  "itens": [
    {
      "order_id": "GC0000001",
      "acao": "reenviar",
      "acao_rotulo": "Reenviar o pedido",
      "situacao": "passou",
      "como": "mensagem",
      "confianca": "alta",
      "feito_em": "2026-01-01T12:00:00Z",
      "travas": [],
      "justificativa": "...",
      "mensagem": { "destinatario": "cd", "assunto": "...", "texto": "..." },
      "envio": { "modo": "simulado", "em": "2026-01-01T11:40:00Z" }
    }
  ],
  "ultima_rodada": { "quando": "2026-01-01T11:40:00Z", "analisados_na_rodada": 0 }
}
```

- `total` conta o que os filtros pegam; `contagem` e `travas` são sempre do conjunto inteiro.
- `como` é `null` em `precisa_de_voce` (ver a tabela acima).
- `envio`: `null` ou o registro do envio simulado. Só existe em caso que passou com `como` `mensagem` ou `reembolso`; nada sai de verdade.
- `ultima_rodada`: `null` antes da primeira rodada diária. Não depende dos filtros.
- A lista não leva valor em reais nem dado do cliente: a frase da justificativa que citar um deles é retirada (se não sobrar nenhuma, `null`), e a mensagem que citar um deles vem `null`. O detalhe do caso traz os dois inteiros.
- **Como em `execucao`,** `mensagem` e `justificativa` citam o número do pedido e podem citar produto, marca, datas e atraso (ao CD, também SKU, lote e centro).

## `GET /api/premissas`

Ganha `valor_em_risco_para_pessoa`, `travas_da_ia`, `cota_do_groq` e `teto_do_claude`; `reembolso` muda de texto.

---

# Décima etapa: a rodada diária

Uma vez por dia, perto das 8h de Brasília, o GitHub Actions ([rodada.yml](../.github/workflows/rodada.yml)) roda `python -m scripts.rodada --blob`. Também dá para disparar à mão (Actions, "Rodada da IA", "Run workflow").

1. Lê os pedidos e as análises no Vercel Blob privado.
2. Investiga as causas, escreve a política e monta o plano do dia, se os dados mudaram. Depois analisa um a um os casos da lista de hoje e os que ficaram sem diretriz, até a cota do provedor. O que já foi analisado sobre os mesmos fatos é pulado.
3. Aplica as travas e registra o envio **simulado** do que passou com mensagem ou reembolso, sem chamar o modelo de novo. Não repete o que já tem registro.
4. Grava `padroes.json`, `politica.json`, `plano.json`, `analises.json` e `rodada.json` no Blob. Em `analises.json`, da política só entra o que já teve envio. O site lê os arquivos (relê a cada 60 s).

O teto de R$ 5.000 soma os envios registrados no mesmo dia do calendário de Brasília, em todas as rodadas do dia. O que fica de fora por causa dele (`teto_do_dia`) é avaliado de novo no dia seguinte.

Sem `--blob`, a mesma rodada usa a pasta `dados/`. O terminal mostra só contagens e por que parou (cota do dia ou segundos de espera pedidos), porque o log do repositório é público.

---

# Décima primeira etapa: a IA manda

O que está aqui vale sobre todo o texto acima quando houver diferença. Onde se lê que a **regra** libera, envia ou reenvia sozinha no dia, leia: a **análise da IA que passou nas travas**.

| Caso | Na fila | `regra` | `decisao` |
| --- | --- | --- | --- |
| Passou nas travas | A IA fez: não ocupa o time. Mensagem conta em `envio_automatico`, reenvio, refação e reembolso em `/api/liberados` (dia 1), e os acompanhados na simulação | `null` | a da IA, origem `ia` |
| Barrado | Vai para uma pessoa (`aprovar` se a ação gasta, senão `assumir`); `motivo` traz as travas | código da primeira trava | a da IA (a da regra, se a resposta foi reprovada) |
| Sem análise (`analise_ia: null`) | Aguardando: ocupa lugar na fila do time e nada sai | `aguardando_ia` | a da regra |

- A IA pode discordar da regra: a trava `discorda_da_regra` não existe mais. As demais valem sobre a ação que ela escolheu (valor em risco até R$ 150, reembolso até R$ 30, reenvio e refação até R$ 60, teto do dia).
- A ordem e os totais de todas as rotas seguem essas decisões, com a mesma conta e a mesma capacidade na ordem de chegada. Alarme falso só sai da fila depois de a IA passar.
- `acao` de `/api/liberados` pode ser `reembolsar`.
- `sugestao` do popup, num caso analisado, é a da IA: `origem: "ia"`, com a justificativa e a mensagem dela.
- Os códigos `agente_passou` e `email_recusado` deixaram de existir. `regra`, `por_regra` e `por_que_pessoa.regra` podem trazer qualquer código de trava ou `aguardando_ia`.
- O que já foi enviado não volta para a fila. Uma análise nova que escolha outra ação vai para uma pessoa (`ja_enviado`).

`analise_ia` de `GET /api/pendencias/{order_id}` traz também `acao_regra_rotulo` (texto): o rótulo da ação que a regra indica para o caso, sem a IA. Use este campo para "a regra indica"; `acao_rotulo` do caso já é a decisão da IA.

Nos itens das listas, `analise_ia.concorda_com_regra` é `true`, `false` ou `null` (resposta reprovada). Na tela, as abas são "Exceções em aberto" e "Exceções tratadas".

## `GET /api/analises/andamento` (nova)

```json
{ "pedidos": ["GC0000001"] }
```

Os pedidos que o agente está analisando agora, marcados pela rodada ou pelo `analisar_pedidos`. Vazia quando não há nenhum. Marca com mais de 5 minutos é ignorada. No site publicado, o servidor relê a marca a cada 10 s, mas o cache do Vercel Blob pode atrasá-la em até 60 s. O resultado de um caso pode aparecer depois que a marca some: a rodada envia as análises ao Blob de 10 em 10.

---

# Décima segunda etapa: a política da IA

A IA decide por grupo de casos, e o código aplica a decisão a cada pedido, com as mesmas travas. Vale a análise individual, se houver; senão, a política. Onde se lê acima "sem análise", leia "sem decisão da IA".

## `GET /api/politica` (nova)

```json
{
  "politica": { "feito_em": "2026-01-01T12:00:00Z", "modelo": "...", "provedor": "anthropic", "simulacoes": 0, "custo_usd": 0.0, "diretrizes": 0 },
  "grupos": [
    {
      "codigo": "avaria_transporte|entregue|transportadora=Transportadora X",
      "rotulo": "Avaria no transporte, já entregue, Transportadora: Transportadora X",
      "casos": 0,
      "valor_em_risco": 0.0,
      "tem_causa": true,
      "diretriz": {
        "acao_rotulo": "Reenviar o pedido",
        "reembolsar_ate": null,
        "reembolsos": 0,
        "cuidados": ["Enviar por outra transportadora"],
        "quem": "agente",
        "confianca": "media",
        "motivo": "...",
        "mensagens": [{ "acao_rotulo": "...", "destinatario": "cd", "assunto": "... {pedido}", "texto": "..." }]
      },
      "resolvidos": 0,
      "para_pessoa": 0,
      "individuais": 0
    }
  ],
  "placar": {
    "faixas": [{ "chance": 0.1, "regra": 0.0, "regra_com_cuidados": 0.0, "ia": 0.0 }],
    "ganha_a_partir_de": { "regra": 0.0, "regra_com_cuidados": 0.0 },
    "sujeitos_a_repetir": { "regra": 0, "regra_com_cuidados": 0, "ia": 0 },
    "acoes_diferentes": 0, "com_cuidado": 0, "cobertos": 0, "total": 0
  }
}
```

- Sem política: `politica` e `placar` são `null`, e `grupos` vem vazia.
- `grupos` vem do maior valor em risco para o menor. `diretriz` é `null` no grupo que a IA não decidiu. Só totais, sem pedido nem cliente; os e-mails são modelos com lacunas entre chaves.
- `resolvidos` e `para_pessoa` são o desfecho dos casos, contando as `individuais`.
- `placar`: o recuperado se a fila inteira fosse tratada de uma vez, em cada `chance` (0 a 1) de o mesmo problema se repetir num reenvio sem cuidado. A chance é premissa nossa. `ganha_a_partir_de` é a chance a partir da qual a política passa cada lado; `null` se não passa.

Nas outras rotas, `analise_ia` traz `origem` (`politica` ou `individual`), também nos itens de `/api/analises`. O detalhe do caso e esses itens trazem `cuidados` (rótulos, vazia nas análises individuais). `contagem` de `/api/analises` ganha `pela_politica`. `/api/premissas` ganha `chance_de_repetir`.
