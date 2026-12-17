# Contrato da API

Combinado entre o front e o back. Quem precisar mudar um campo muda primeiro aqui.

Regras gerais:

- Tudo em JSON, com valores em reais como número (`1234.56`) e datas como `AAAA-MM-DD`. Quem formata é o front.
- "Hoje" é sempre 30/09/2026, a data de referência dos dados.
- Os códigos (`reenviar`, `atraso_entrega`) vão sem acento. Os textos para a tela vão nos campos `rotulo`, `motivo` e `descricao`.
- Nenhuma resposta traz `customer_id`, porque o link final é público.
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

Onde as exceções se concentram. Só concentração: os dados não trazem o total de pedidos da operação, então não existe "taxa de falha" aqui.

```json
{
  "causas": [
    {
      "codigo": "rota_express_nordeste",
      "titulo": "Rota Express no Nordeste",
      "excecao": "Atraso e rastreio parado",
      "casos": 0,
      "total": 0,
      "percentual": 0.0,
      "valor_em_risco": 0.0,
      "tratamento": "processo",
      "acao": "O que mudar",
      "responsavel": "Área responsável"
    }
  ],
  "resumo": {
    "processo": { "quantidade": 0, "valor_em_risco": 0.0 },
    "caso_a_caso": { "quantidade": 0, "valor_em_risco": 0.0 }
  }
}
```

`percentual` vai de 0 a 100. `total` são os casos daquele tipo de exceção. No `resumo`, `quantidade` conta pedidos, não causas.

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

Um pedido investigado passa a ter `origem: "ia"`, com a decisão, o custo e o valor da IA, na lista, no detalhe e em `/api/decisoes`. A posição na fila e os números de `/api/resumo` e `/api/impacto` continuam os da regra.

## Aprovação

Fica só no navegador de quem está usando (`localStorage`), porque o link é público e sem login. Aprovar não envia nada de verdade, e a tela precisa dizer isso.

---

# Terceira etapa: envio automático das tratativas sem aprovação

O que está aqui vale sobre o texto acima quando houver diferença.

## Regra

- O envio é **simulado**: nada sai e nada é gravado. É regra no código, sem IA, derivada da fila da regra. Uma investigação da IA depois não desfaz o envio nem muda o texto.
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

