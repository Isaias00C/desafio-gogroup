# Contrato da API

O que cada rota devolve hoje. Combinado entre o front e o back: quem precisar mudar um campo muda primeiro aqui.

Regras gerais:

- Tudo em JSON, com valores em reais como número (`1234.56`) e datas como `AAAA-MM-DD`. Quem formata é o front.
- "Hoje" é sempre 30/09/2026, a data de referência dos dados.
- Os códigos (`reenviar`, `atraso_entrega`) vão sem acento. Os textos para a tela vão em `rotulo`, `motivo` e parecidos.
- Todas as rotas são `GET` e só leem o que os scripts já gravaram, menos uma: `POST /api/pendencias/{order_id}/analise` chama o modelo de IA na hora, e não grava a decisão.
- Erros seguem o padrão do FastAPI: `{"detail": "..."}`. Sem os arquivos de dados, a API responde 503 com uma mensagem clara.
- Nas rotas com lista, `pagina` começa em 1 e `por_pagina` vai até 150 (padrão 50).
- Nos exemplos, os números são zeros e os pedidos são inventados.

| Rota | O que traz |
| --- | --- |
| [`/api/health`](#get-apihealth) | Se o servidor e as regras estão de pé |
| [`/api/resumo`](#get-apiresumo) | Os totais do dia |
| [`/api/pendencias`](#get-apipendencias) | A lista de hoje do time |
| [`/api/pendencias/{order_id}`](#get-apipendenciasorder_id) | Um caso da lista, com os dados do pedido |
| [`POST /api/pendencias/{order_id}/analise`](#post-apipendenciasorder_idanalise) | A IA analisa o caso na hora, passo a passo |
| [`/api/analises`](#get-apianalises) | O que a IA decidiu em cada pedido |
| [`/api/analises/andamento`](#get-apianalisesandamento) | O que a IA está analisando agora |
| [`/api/liberados`](#get-apiliberados) | Reenvios, refações e reembolsos que saíram sem aprovação |
| [`/api/acompanhamento`](#get-apiacompanhamento) | A simulação dos casos que esperam resposta |
| [`/api/acompanhamento/casos`](#get-apiacompanhamentocasos) | Os casos que o agente conduz sozinho |
| [`/api/politica`](#get-apipolitica) | A política da IA por grupo e o placar |
| [`/api/plano`](#get-apiplano) | Como o agente dividiu as vagas do dia |
| [`/api/causas`](#get-apicausas) | As maiores causas, apontadas pelo agente |
| [`/api/briefing`](#get-apibriefing) | O resumo escrito para a gestão e o operador |
| [`/api/corrida`](#get-apicorrida) | Ordem de chegada contra agente mais time, até zerar |
| [`/api/limites`](#get-apilimites) | O resultado com outros limites de gasto |
| [`/api/impacto`](#get-apiimpacto) | Curva, cenários e comparação de um dia |
| [`/api/decisoes`](#get-apidecisoes) | Quantos casos em cada ação |
| [`/api/premissas`](#get-apipremissas) | Tudo o que entra na conta |

## Conceitos

### Quem decide

1. A IA escreve uma **política** por grupo de casos e analisa um a um os pedidos da lista de hoje. Vale a análise individual, se houver; senão, a política.
2. O código aplica as **travas**, com os limites de [regras-do-agente.md](../backend/agente/docs/regras-do-agente.md).

| Desfecho | O que acontece | `regra` |
| --- | --- | --- |
| Passou nas travas | A IA fez, com envio **simulado**. Não ocupa vaga do time | `null` |
| Barrado | Vai para uma pessoa, com a recomendação da IA | código da primeira trava |
| Sem decisão da IA | Aguarda: ocupa lugar na fila do time e nada sai | `aguardando_ia` |

A regra escrita no código não decide nada no site. Ela aparece em `acao_regra_rotulo`, em `concorda_com_regra` e no placar, para comparar.

### Termos

| Termo | Significado |
| --- | --- |
| `valor_em_risco` | Perda esperada, em reais, se ninguém tratar o pedido |
| `valor_recuperavel` | Eficácia da ação × valor em risco − custo dela. O custo é pago mesmo quando não funciona, então pode ser negativo |
| `posicao` | Lugar na fila, a partir de 1 |
| `dias_atraso` | Dias úteis de atraso contra a data prometida correta |
| Alarme falso | Aberto como atraso, mas no prazo pela regra de dias úteis. Sai da fila quando a IA confirma |
| Reserva | Até 30 das 150 vagas do dia, para os maiores atrasos sem entrega, acima de 10 dias úteis, mesmo sem valor a recuperar. Pagamento pendente não entra |
| Acompanhado | Caso em que a mensagem saiu ou que já esperava resposta. Não ocupa vaga; volta se passar a precisar de uma pessoa |
| Teto do dia | Soma máxima do que sai sem aprovação. O dia é o dos dados, 30/09/2026: conta tudo o que já foi registrado e não recomeça com o calendário |

A lista do dia segue esta ordem: a reserva, o plano do dia da IA e, no resto, o esforço (simples primeiro) e o maior valor recuperável.

### Ações

| Código | Rótulo | Gasta dinheiro |
| --- | --- | --- |
| `encerrar_alarme_falso` | Encerrar alarme falso | não |
| `cobrar_transportadora` | Cobrar a transportadora | não |
| `avisar_cliente` | Avisar o cliente (na ruptura, "da falta de estoque") | não |
| `confirmar_endereco` | Confirmar o endereço | não |
| `lembrar_pagamento` | Lembrar do pagamento | não |
| `reenviar` | Reenviar o pedido | sim |
| `refazer_personalizacao` | Refazer a personalização | sim |
| `reembolsar` | Reembolsar o cliente | sim |

As que gastam dinheiro saem sozinhas só dentro dos limites. Fora deles, pedem aprovação.

### Códigos de `regra` e de trava

O campo `regra` diz por que um caso depende de uma pessoa. A frase pronta vem em `rotulo` ou dentro de `motivo`.

| Código | Quando |
| --- | --- |
| `risco_alto` | Valor em risco acima do limite |
| `reembolso_acima_do_limite`, `acima_do_limite`, `teto_do_dia` | A ação passa de um limite de dinheiro |
| `custa_mais` | A ação custa mais do que se espera recuperar |
| `em_analise` | Uma pessoa já cuida do pedido |
| `lote_bloqueado`, `so_atraso`, `segundo_reenvio` | O reenvio poderia repetir o erro ou não tem prova |
| `atraso_longo_sem_valor` | Pouco a recuperar, mas o atraso longo mantém o caso com o time |
| `confianca_baixa`, `ia_passou` | A IA não teve certeza ou preferiu uma pessoa |
| `resposta_reprovada`, `texto_reprovado` | O que a IA escreveu não passou na conferência do código |
| `mencao_juridica` | O caso cita Procon, Reclame Aqui ou advogado |
| `ja_enviado` | O agente já mandou outra ação deste pedido |
| `regras_indisponiveis` | O arquivo de regras é inválido: nada que gaste dinheiro sai sozinho |
| `aguardando_ia` | A IA ainda não decidiu. Não é trava |

Só no acompanhamento: `sem_retorno`, `limite_de_mensagens`, `ameaca`, `sem_leitura`, `sem_certeza`, `pede_decisao`, `nao_confere`, `fora_da_politica`, `ordem_ao_sistema`, `sem_confirmacao`, `reenvio_sem_prova` e `reembolso`.

### O que não sai

O link é público e sem login.

- Nenhuma resposta traz o código do cliente (`customer_id`) nem o total de compras dele.
- Nas listas, só o código do pedido, a decisão e os textos da IA. A justificativa perde a frase que citar valor em reais ou dado do cliente, e a mensagem que citar um deles vem `null`. Os textos podem citar produto, marca, datas e atraso (ao CD, também SKU, lote e centro).
- Os dados do pedido saem só em `/api/pendencias/{order_id}`, e só para os casos da lista de hoje.

## GET /api/health

`{"status": "ok", "regras": "ok"}`. Sem o arquivo de regras, ou com valor inválido: `{"status": "ok", "regras": "invalidas", "aviso": "Texto para a tela"}`.

## GET /api/resumo

```json
{
  "data_referencia": "2026-09-30",
  "total_excecoes": 0, "valor_pago_total": 0.0, "valor_em_risco": 0.0, "valor_recuperavel": 0.0,
  "capacidade_dia": 150, "dias_de_fila": 0.0, "alarmes_falsos": 0, "aguardando_aprovacao": 0,
  "hoje": {
    "pedidos": 150, "recuperavel_nossa_fila": 0.0, "recuperavel_ordem_chegada": 0.0, "ganho": 0.0,
    "recuperavel_por_valor_pago": 0.0, "custo_acoes": 0.0,
    "valor_pago_nossa_fila": 0.0, "valor_pago_ordem_chegada": 0.0,
    "requer_aprovacao": 0, "reserva_atraso": 0, "custo_reserva_atraso": 0.0
  },
  "faixa_hoje": { "minimo": 0.0, "maximo": 0.0 },
  "envio_automatico": {
    "enviados": 0, "para_pessoa": 0, "recuperavel_em_espera": 0.0,
    "liberados_hoje": 0, "gasto_hoje": 0.0, "recuperavel_liberado_hoje": 0.0,
    "recuperavel_automatico": 0.0, "recuperavel_time": 0.0, "recuperavel_hoje": 0.0,
    "ganho_sobre_sem_envio": 0.0, "tratativas_hoje": 0, "requer_aprovacao_time": 0,
    "dias_de_fila": 0.0, "minutos_por_tratativa": 0.0,
    "por_faixa": [{ "codigo": "sem_atraso", "rotulo": "Sem atraso", "quantidade": 0 }],
    "custo_reserva_atraso": 0.0
  },
  "automacao": {
    "regras_ok": true, "limite_por_acao": 60.0, "teto_por_dia": 20000.0,
    "liberados": 0, "gasto": 0.0, "recuperavel": 0.0,
    "por_dia": [{ "dia": 1, "data": "2026-09-30", "quantidade": 0, "gasto": 0.0, "recuperavel": 0.0 }],
    "enviados_sem_valor": 0, "nao_enviados": 0, "outra_impressora": 0,
    "precisam_de_pessoa_antes": 0, "precisam_de_pessoa": 0,
    "dias_de_trabalho_antes": 0.0, "dias_de_trabalho": 0.0,
    "por_regra": [{ "codigo": "em_analise", "rotulo": "Frase genérica", "quantidade": 0 }]
  }
}
```

`hoje`, `faixa_hoje` e o `dias_de_fila` da raiz são **sem automação**: um dia em que o time trata tudo, com as mesmas ações.

| Campo | Significado |
| --- | --- |
| `hoje.custo_acoes` | Quanto a empresa gasta para executar as ações dos 150 |
| `hoje.recuperavel_por_valor_pago` | Recuperável se os 150 fossem só os de maior valor pago |
| `custo_reserva_atraso` | O que o dia deixa de recuperar por causa da reserva |
| `faixa_hoje` | O mesmo dia no pior e no melhor cenário |

`envio_automatico` é o dia de hoje **com** a automação:

| Campo | Significado |
| --- | --- |
| `enviados`, `por_faixa` | Mensagens que saíram hoje, incluindo as que saem sem valor a recuperar, e por faixa de atraso |
| `para_pessoa` | Quantos já esperavam resposta. Apesar do nome, é o agente que acompanha |
| `recuperavel_em_espera` | Valor recuperável desses, fora da conta do dia |
| `liberados_hoje`, `gasto_hoje`, `recuperavel_liberado_hoje` | Reenvios, refações e reembolsos que saíram sem aprovação |
| `recuperavel_automatico` | Mensagens + liberados |
| `recuperavel_hoje` | `recuperavel_automatico` + os 150 do time |
| `tratativas_hoje` | Enviados + liberados + os 150 do time |
| `dias_de_fila` | O que precisa de uma pessoa ÷ 150. É o mesmo que `automacao.dias_de_trabalho` |
| `minutos_por_tratativa` | Tempo de pessoa em média: 150 × 12 ÷ `tratativas_hoje` |

`automacao` olha a fila inteira, e não só hoje:

| Campo | Significado |
| --- | --- |
| `precisam_de_pessoa`, `precisam_de_pessoa_antes` | Casos que dependem de uma pessoa logo de saída, com e sem a automação do que gasta dinheiro. Não contam o que o agente acompanha |
| `dias_de_trabalho`, `dias_de_trabalho_antes` | Esses casos ÷ 150 |
| `nao_enviados` | Lembrete ou aviso que custa mais do que salva: só fica registrado |
| `enviados_sem_valor` | Mensagens que saem mesmo custando mais do que salvam, ou sem nada a recuperar ainda |
| `outra_impressora` | Refações que precisam sair de outra impressora |
| `por_regra` | Divide `precisam_de_pessoa`, da regra com mais casos para a com menos |

## GET /api/pendencias

O que depende de uma pessoa hoje: até 150 casos, na ordem da fila. Parâmetros: `tipo` (`aprovar` ou `assumir`), `pagina` e `por_pagina`.

```json
{
  "total": 0, "pagina": 1, "por_pagina": 50, "aprovar": 0, "assumir": 0,
  "por_regra": [{ "codigo": "teto_do_dia", "rotulo": "...", "quantidade": 0 }],
  "analisados_ia": 0,
  "itens": [
    {
      "order_id": "GC0000001", "tipo": "aprovar",
      "acao": "reenviar", "acao_rotulo": "Reenviar o pedido",
      "motivo": "Por que está na lista e por que precisa de uma pessoa",
      "regra": "teto_do_dia",
      "outra_impressora": false, "reserva_atraso": false, "do_plano": true,
      "revisao_ia": null,
      "complexidade": "simples", "complexidade_origem": "ia",
      "analise_ia": {
        "situacao": "precisa_de_voce", "origem": "politica", "confianca": "media",
        "feito_em": "2026-01-01T12:00:00Z", "concorda_com_regra": true,
        "travas": [{ "codigo": "teto_do_dia", "rotulo": "..." }]
      }
    }
  ]
}
```

- `aprovar`: a ação gasta dinheiro. `assumir`: o resto.
- `por_regra` conta todas as pendências de hoje, sem o filtro `tipo`.
- `do_plano`: entrou pelo plano do dia do agente. `reserva_atraso`: entrou por uma vaga reservada.
- `complexidade`: `simples`, `media` ou `complexa`, com `complexidade_origem` `ia` ou `estimativa`. As duas são `null` sem decisão da IA.
- `analise_ia` é o resumo da decisão, no mesmo formato em `/api/liberados` e `/api/acompanhamento/casos`. `origem` é `politica` ou `individual`. `null` se a IA ainda não decidiu.
- `analisados_ia`: quantos casos do conjunto filtrado, em todas as páginas, têm decisão da IA.
- `revisao_ia` (`{"concorda", "confianca"}`) vem do script antigo `investigar_lote`. Sem ele, é `null`.

## GET /api/pendencias/{order_id}

O caso aberto. É a **única rota com dado de pedido e de cliente**, porque o operador precisa deles para decidir. Pedido fora da lista de hoje: `404`, com `{"detail": "Esse pedido não está na lista de hoje."}`.

```json
{
  "order_id": "GC0000001", "tipo": "aprovar",
  "acao": "reenviar", "acao_rotulo": "Reenviar o pedido",
  "posicao": 3, "reserva_atraso": false, "outra_impressora": false,
  "excecao": {
    "tipo": "extravio", "tipo_rotulo": "Extravio",
    "status": "aberta", "status_rotulo": "Aberta",
    "produto": "Caneca de teste", "qtd_itens": 2, "valor": 120.0,
    "transportadora": "Transportadora Teste", "uf": "SP",
    "data_prometida": "2026-09-08", "dias_atraso": 15, "entregue": false
  },
  "cliente": { "n_pedidos": 4, "alto_valor": false, "receita_alto_valor": 1500.0, "excecoes_abertas": 2 },
  "probabilidades": {
    "cancelar": 0.4, "cancelar_origem": "premissa",
    "recompra": 0.28, "recompra_mal_resolvido": 0.14, "recompra_entra_no_risco": true
  },
  "risco": {
    "cancelamento": 0.0, "reenvio": 0.0, "atendimento": 0.0, "recompra": 0.0,
    "total": 0.0, "valor_recuperavel": 0.0
  },
  "por_que_pessoa": {
    "regra": "risco_alto", "rotulo": "...", "motivo": "Frase completa, com o lugar na fila",
    "custo_acao": 0.0, "limite_por_acao": 60.0, "teto_por_dia": 20000.0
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
    "justificativa": "Frase da IA", "origem": "ia",
    "passou_para_pessoa": false, "revisao_ia": null,
    "mensagem": { "destinatario": "cd", "assunto": "...", "texto": "..." }
  },
  "analise_ia": {
    "situacao": "precisa_de_voce", "origem": "politica",
    "acao": "reenviar", "acao_rotulo": "Reenviar o pedido",
    "acao_regra_rotulo": "Reenviar o pedido", "concorda_com_regra": true,
    "cuidados": ["Enviar por outra transportadora"],
    "diagnostico": null, "justificativa": "...", "confianca": "media",
    "complexidade": "simples", "complexidade_motivo": null,
    "motivo_para_pessoa": null, "consultas": [],
    "travas": [{ "codigo": "risco_alto", "rotulo": "...", "valor": 180.0, "limite": 150.0 }],
    "mensagem": { "destinatario": "cd", "assunto": "...", "texto": "..." },
    "provedor": "anthropic", "modelo": "claude-haiku-5-5",
    "feito_em": "2026-01-01T12:00:00Z", "envio": null
  }
}
```

| Campo | Significado |
| --- | --- |
| `acao` | A ação da IA. É a da regra só quando a resposta da IA foi reprovada ou não existe |
| `cliente.alto_valor` | Total de compras do cliente acima de `receita_alto_valor`. O total não vem na resposta |
| `cliente.excecoes_abertas` | Exceções abertas do cliente, contando esta e sem os alarmes falsos |
| `probabilidades.cancelar_origem` | `tabela_de_atraso` (do desafio), `entregue` (zero) ou `premissa` (nossa) |
| `probabilidades.recompra_entra_no_risco` | `false` quando o caso não conta para a recompra (pagamento pendente e atraso no prazo) |
| `risco` | As parcelas do valor em risco, o `total` e o `valor_recuperavel` da ação. A recompra já vem dividida entre as exceções do cliente |
| `por_que_pessoa` | A `regra`, a frase dela e os limites, para explicar: "custa R$ X; o agente faz sozinho até R$ 60" |
| `opcoes` | Todas as ações possíveis, com custo e valor. `escolhida` marca a de `acao` |
| `outras_excecoes` | As outras exceções abertas do mesmo cliente, na ordem da fila |
| `sugestao` | O que a tela mostra como recomendação, com a mensagem pronta. `origem` é `regra` só sem decisão da IA. `passou_para_pessoa` é sempre `false` |

Em `analise_ia`:

| Campo | Significado |
| --- | --- |
| `situacao` | `passou` ou `precisa_de_voce` |
| `cuidados` | O que fazer diferente para o erro não se repetir. Vem da política; vazia nas análises individuais |
| `acao_regra_rotulo`, `concorda_com_regra` | O que a regra indicaria e se a IA escolheu o mesmo |
| `diagnostico`, `complexidade_motivo`, `consultas` | Só na análise individual |
| `motivo_para_pessoa` | Por que a IA preferiu passar o caso, ou `null` |
| `travas` | Todas as que pegaram o caso. `valor` e `limite` são `null` quando a trava não é numérica |

Custo, valor, chances e risco saem sempre do cálculo. A IA escolhe a ação e escreve os textos, que o código confere. Um campo reprovado na conferência vem `null`.

`pode_analisar` diz se o servidor tem `ANTHROPIC_API_KEY`. A do Groq não basta: uma análise passa dos tokens por minuto do plano grátis. Sem ela, a tela não mostra o botão da análise ao vivo.

## POST /api/pendencias/{order_id}/analise

O agente analisa um caso da lista de hoje, com as mesmas instruções, conferência e travas da rodada. A resposta chega aos poucos, em `application/x-ndjson`: um JSON por linha.

```json
{"evento": "passo", "texto": "Investigou a causa provável"}
{"evento": "resultado", "analise": {}, "mesma_acao": true, "segundos": 0.0, "tokens": 0, "custo_usd": 0.0}
```

- A última linha é `resultado` ou `{"evento": "erro", "texto": "..."}`. `analise` tem o formato de `analise_ia`.
- `mesma_acao` compara com a decisão em vigor. É `null` quando a conferência recusou as duas respostas.
- **Não grava a decisão** e não muda a fila nem os totais: quem escreve `analises.json` é só a rodada.
- Limites: 20 por dia, somando todos os servidores ligados ao mesmo Blob (o da sua máquina também, se o `.env` apontar para ele), 5 por visitante, US$ 0,05 e 55 segundos por análise. O do visitante é aproximado, porque cada servidor conta o seu.
- Erros antes de começar: 404 (fora da lista de hoje), 429 (limite) e 503 (sem `ANTHROPIC_API_KEY`).

## GET /api/analises

O que a IA decidiu, da decisão mais recente para a mais antiga (`feito_em`); no empate, na ordem da fila. Parâmetros: `situacao` (`passou` ou `precisa_de_voce`), `trava` (um código), `pagina` e `por_pagina`.

```json
{
  "total": 0, "pagina": 1, "por_pagina": 50,
  "contagem": { "analisados": 0, "passou": 0, "precisa_de_voce": 0, "pela_politica": 0 },
  "travas": [{ "codigo": "risco_alto", "rotulo": "...", "casos": 0 }],
  "itens": [
    {
      "order_id": "GC0000001", "origem": "politica", "cuidados": [],
      "acao": "reenviar", "acao_rotulo": "Reenviar o pedido",
      "situacao": "passou", "como": "mensagem", "confianca": "alta",
      "feito_em": "2026-01-01T12:00:00Z",
      "envio": { "modo": "simulado", "em": "2026-01-01T11:40:00Z" },
      "travas": [],
      "justificativa": "...",
      "mensagem": { "destinatario": "cd", "assunto": "...", "texto": "..." }
    }
  ],
  "anterior_em": null,
  "ultima_rodada": { "quando": "2026-01-01T11:40:00Z", "analisados_na_rodada": 0 }
}
```

- `total` conta o que os filtros pegam; `contagem` e `travas` são do conjunto inteiro. Um caso pode ter mais de uma trava.
- `como`, só em `passou`: `mensagem`, `reembolso`, `encerramento` (alarme falso), `acompanhamento` (já esperava resposta: não manda outra) ou `registro` (a mensagem não compensa).
- `envio` é `null` até a rodada registrar o envio simulado.
- Só aparece a decisão que ainda vale: feita sobre os mesmos fatos que o caso tem agora, com as travas e a conferência de texto de agora.
- `anterior_em` é o `feito_em` do item logo antes da página, `null` na primeira. A tela usa para encaixar pela hora o que o operador aprovou no navegador.
- `ultima_rodada` é `null` antes da primeira rodada.

## GET /api/analises/andamento

`{ "pedidos": ["GC0000001"] }`: os pedidos que o agente está analisando agora. Vazia quando não há nenhum. Marca com mais de 5 minutos é ignorada. No site publicado, o cache do Vercel Blob pode atrasá-la em até 60 segundos.

## GET /api/liberados

Reenvios, refações e reembolsos que saíram sem aprovação, sem valor por pedido. Parâmetros: `dia` (a partir de 1), `pagina` e `por_pagina`.

```json
{
  "simulado": true, "total": 0, "executados_pela_ia": 0, "analisados_ia": 0, "pagina": 1, "por_pagina": 50,
  "por_dia": [{ "dia": 1, "data": "2026-09-30", "quantidade": 0, "gasto": 0.0, "recuperavel": 0.0 }],
  "itens": [
    {
      "order_id": "GC0000001", "dia": 1, "data": "2026-09-30",
      "acao": "reenviar", "acao_rotulo": "Reenviar o pedido", "outra_impressora": false,
      "execucao": {
        "resultado": "enviado", "feito_em": "2026-01-01T12:00:00Z", "envio": "simulado",
        "destinatario": "cd", "assunto": "...", "texto": "...", "motivo": null
      },
      "analise_ia": null
    }
  ]
}
```

- O que passa nas travas sai hoje, então só existe o dia 1. O que não cabe no teto vai para o time.
- `execucao` é `null` até a rodada registrar o envio, ou quando o e-mail cita valor em reais ou dado do cliente. Os itens com `execucao` vêm primeiro, e `executados_pela_ia` conta quantos são.

## GET /api/acompanhamento

Os casos que esperam resposta, simulados por 10 dias úteis a partir de 30/09/2026, sempre com o mesmo resultado. O funcionamento está em [agente-acompanhamento.md](agente-acompanhamento.md).

```json
{
  "simulado": true, "total_casos": 0, "teto_por_dia": 20000.0,
  "reenvios_sem_aprovacao": { "quantidade": 0, "gasto": 0.0 },
  "dias": [{
    "dia": 0, "data": "2026-09-30", "gasto_sem_aprovacao": 0.0,
    "aguardando_resposta": 0, "aguardando_entrega": 0, "aguardando_teto": 0,
    "aguardando_aprovacao": 0, "com_pessoa": 0, "encerrado": 0,
    "voltaram_para_fila": 0, "fila_do_time": 0, "tratados_pelo_time": 0, "restam_na_fila": 0
  }],
  "encerrados_por_motivo": [{ "codigo": "resolvido", "rotulo": "Resolvido", "quantidade": 0 }],
  "passos_do_agente": [{ "codigo": "repassar", "rotulo": "Repassou a informação", "quantidade": 0 }],
  "leituras": { "por_ia": 0, "por_regra": 0 },
  "precisam_de_pessoa": [{
    "order_id": "GC0000001", "tipo": "aprovar", "acao": "reembolsar", "acao_rotulo": "Reembolsar o cliente",
    "motivo": "Frase curta e genérica", "regra": "reembolso", "desde_dia": 1
  }],
  "precisam_de_pessoa_total": { "total": 0, "aprovar": 0, "assumir": 0 }
}
```

- `dias` vai de 0 a 10. `gasto_sem_aprovacao` soma tudo o que saiu sem aprovação no dia, da fila e daqui, e não passa do teto.
- `fila_do_time` é o que sobrou mais o que voltou; `tratados_pelo_time`, até 150; `restam_na_fila` passa para o dia seguinte.
- A fila do time é só contagem: aprovações não são simuladas. Por isso `aguardando_aprovacao` e `com_pessoa` somam todos os que voltaram, e `reembolsado` vem zerado em `encerrados_por_motivo`.
- `passos_do_agente` inclui os passos do código quando ninguém responde. `leituras` conta quantas respostas foram interpretadas com a leitura da IA e quantas só pelo código.
- `pagina` e `por_pagina` paginam só `precisam_de_pessoa`: os casos que terminam em `aguardando_aprovacao` (`aprovar`) ou `com_pessoa` (`assumir`).

## GET /api/acompanhamento/casos

Os casos conduzidos que, no último dia simulado, não dependem de uma pessoa. Parâmetros: `pagina` e `por_pagina`.

```json
{
  "total": 0, "executados_pela_ia": 0, "enviados_fora_da_lista": 0, "analisados_ia": 0, "pagina": 1, "por_pagina": 50,
  "itens": [
    {
      "order_id": "GC0000001",
      "acao": "cobrar_transportadora", "acao_rotulo": "Cobrar a transportadora",
      "estado": "encerrado", "situacao_rotulo": "Resolvido", "ultimo_passo_rotulo": "Encerrou o caso",
      "leitura": "ia", "execucao": null, "analise_ia": null
    }
  ]
}
```

- `estado`: `aguardando_resposta`, `aguardando_entrega`, `aguardando_teto` ou `encerrado`.
- `acao` é `reenviar` quando o agente reenviou o pedido. `leitura` é `ia` se alguma resposta foi interpretada com a leitura da IA.
- `execucao` tem o formato de `/api/liberados`. `enviados_fora_da_lista` conta os e-mails de casos que a simulação manda depois para uma pessoa.

## GET /api/politica

O que a IA decidiu para cada grupo de casos: mesmo problema, mesma situação e mesma causa.

```json
{
  "politica": { "feito_em": "2026-01-01T12:00:00Z", "modelo": "...", "provedor": "anthropic", "simulacoes": 0, "custo_usd": 0.0, "diretrizes": 0 },
  "grupos": [
    {
      "codigo": "avaria_transporte|entregue|transportadora=Transportadora X",
      "rotulo": "Avaria no transporte, já entregue, Transportadora: Transportadora X",
      "casos": 0, "valor_em_risco": 0.0, "tem_causa": true,
      "diretriz": {
        "acao_rotulo": "Reenviar o pedido",
        "reembolsar_ate": null, "reembolsos": 0,
        "cuidados": ["Enviar por outra transportadora"],
        "quem": "agente", "confianca": "media", "motivo": "...",
        "mensagens": [{ "acao_rotulo": "...", "destinatario": "cd", "assunto": "... {pedido}", "texto": "..." }]
      },
      "resolvidos": 0, "para_pessoa": 0, "individuais": 0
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
- `grupos` vem do maior valor em risco para o menor. `diretriz` é `null` no grupo que a IA não decidiu. Só totais, sem pedido nem cliente; os e-mails são modelos com lacunas entre chaves, que o código preenche.
- `reembolsar_ate`: nos pedidos em que o reembolso custa até esse valor, a ação vira reembolso. `reembolsos` conta quantos são.
- `resolvidos` e `para_pessoa` são o desfecho dos casos, contando as `individuais`.
- `placar`: o recuperado se a fila inteira fosse tratada de uma vez, em cada `chance` (0 a 1) de o mesmo problema se repetir num reenvio sem cuidado. A chance é premissa nossa. `regra_com_cuidados` usa os cuidados escritos à mão no código. `ganha_a_partir_de` é a chance a partir da qual a política passa cada lado; `null` se não passa.

## GET /api/plano

Como o agente dividiu as vagas do dia do time.

```json
{
  "capacidade_dia": 150, "reserva_atraso": 30,
  "plano": {
    "resumo": "...", "feito_em": "2026-01-01T12:00:00Z", "modelo": "...", "simulacoes": 0,
    "frentes": [{ "grupo": "extravio", "rotulo": "...", "vagas": 0, "motivo": "...", "recuperavel": 0.0 }],
    "recuperavel": 0.0, "recuperavel_padrao": 0.0
  }
}
```

- `plano` é `null` sem plano gravado, ou quando ele recupera menos de 90% da ordem padrão na fila de agora. Nos dois casos vale a ordem padrão.
- `frentes` vem na ordem de ataque. `vagas` e `recuperavel` são contados na lista de hoje; `resumo` e `motivo` são da IA, que só recebe totais por tipo de problema.
- `recuperavel` e `recuperavel_padrao` são do dia inteiro do time, com a reserva dos atrasos longos.

## GET /api/causas

As maiores causas das exceções, apontadas pelo agente. Só concentração: os dados não trazem o total de pedidos da operação, então não existe "taxa de falha" aqui.

```json
{
  "causas": [
    {
      "codigo": "falha_personalizacao|maquina=IMP-02",
      "titulo": "Impressora: IMP-02", "excecao": "Falha de personalização",
      "casos": 0, "total": 0, "percentual": 0.0, "percentual_nos_outros": 0.0, "valor_em_risco": 0.0,
      "explicacao": "Hipótese da IA", "acao": "O que mudar", "responsavel": "Área responsável"
    }
  ],
  "resumo": {
    "causas": { "quantidade": 0, "valor_em_risco": 0.0 },
    "resto": { "quantidade": 0, "valor_em_risco": 0.0 }
  },
  "prazo_errado": {
    "pedidos": 0, "data_antes_da_correta": 0, "atrasos_abertos": 0, "alarmes_falsos": 0,
    "entregues_no_prazo": 0, "ainda_no_prazo": 0, "acao": "O que mudar", "responsavel": "Área responsável"
  },
  "investigacao": { "feito_em": "2026-01-01T10:00:00Z", "consultas": 0 }
}
```

- O agente cruza os dados e registra até 5 causas. O código mede cada uma, recusa o que não se concentra e soma o valor em risco. `explicacao`, `acao` e `responsavel` são texto da IA; o resto é conta do código, refeita a cada resposta.
- `causas` vem na ordem que o agente registrou, que pode não seguir o valor. Cada pedido conta em uma causa só.
- `percentual` (0 a 100) é a parte dos casos do tipo (`total`) que cai na causa. `percentual_nos_outros` é a parte do mesmo recorte nos outros tipos de problema.
- `resumo.causas` soma as causas listadas; `resumo.resto`, o que sobra da fila. `quantidade` conta pedidos.
- `prazo_errado` é achado do código, não da IA, e vem mesmo sem investigação: o sistema soma o prazo em dias corridos, e a regra usa dias úteis. `alarmes_falsos` são os atrasos abertos que, pela data correta, não são atrasos (`entregues_no_prazo` + `ainda_no_prazo`). Não entra em `resumo.causas`, porque não tem valor em risco.
- Sem investigação gravada, `causas` vem vazia e `investigacao` é `null`.

## GET /api/briefing

```json
{
  "gerado_em": "2026-01-01T12:00:00Z",
  "data_referencia": "2026-09-30",
  "origem_dados": "Arquivos do desafio: uma foto de 30/09/2026, não é tempo real",
  "qualidade": ["Frase sobre um problema encontrado nos dados, com a quantidade"],
  "autor": "ia",
  "numeros": {
    "risco": {
      "perda_esperada": 0.0, "atrasados_longos": 0, "atraso_acima_de": 10,
      "excecoes": 0, "capacidade_dia": 150, "dias_de_fila": 0.0,
      "gargalos": [{ "titulo": "...", "casos": 0, "total": 0, "valor_em_risco": 0.0 }]
    },
    "fazer": { "hoje": 0, "aprovar": 0, "assumir": 0, "atrasos_longos": 0, "pelo_plano": 0 },
    "feito": {
      "mensagens": 0, "liberados": 0, "gasto_liberado": 0.0, "acompanhados": 0,
      "dias": 10, "resolvidos": 0, "com_pessoa": 0, "aguardando_aprovacao": 0
    }
  },
  "gestao": [{ "pergunta": "Destaque", "resposta": "..." }],
  "operador": [{ "pergunta": "Destaque", "resposta": "..." }]
}
```

- `gargalos` traz até 3 causas de `/api/causas`, na mesma ordem.
- `feito.resolvidos` (resolvidos e reenviados), `com_pessoa` e `aguardando_aprovacao` vêm da simulação, no último dia.
- `autor` é `ia` quando as frases são do modelo; senão, `regra`. A redação da IA vale enquanto a frase do código for a mesma. Quando só os números mudam, o código põe os de hoje no texto dela; se muda a causa principal, volta a frase do código até `redigir_briefing` rodar de novo.

## GET /api/corrida

A aba Resultados: a ordem de chegada, só com o time, contra o agente de IA mais o time, até as duas filas zerarem. Não há projeção: o que a IA não decidiu conta como trabalho do time.

```json
{
  "capacidade_dia": 150, "total": 0, "encerrados": 0, "casos": 0, "do_agente": 0, "do_time": 0, "analisados": 0,
  "dias_chegada": 0, "dias_agente": 0, "atrasos_longos": 0, "clientes_alto_valor": 0, "custo_acoes": 0.0,
  "lados": {
    "chegada": { "horas_time": 0.0, "espera_media_dias": 0.0, "atrasos_longos_dia1": 0, "alto_valor_dia1": 0, "custo_ia_usd": 0.0 },
    "agente": { "horas_time": 0.0, "espera_media_dias": 0.0, "atrasos_longos_dia1": 0, "alto_valor_dia1": 0, "custo_ia_usd": 0.0 }
  },
  "chance_media": { "chegada": 0.0, "agente": 0.0 },
  "dias": [{
    "dia": 1,
    "chegada": { "tratados": 0, "recuperado": 0.0, "perdido": 0.0, "restam": 0, "em_risco": 0.0 },
    "agente": { "tratados": 0, "recuperado": 0.0, "perdido": 0.0, "restam": 0, "em_risco": 0.0 }
  }]
}
```

- `total` são todas as exceções: `casos` (na fila) mais `encerrados` (alarmes falsos que o agente confirmou, fora da corrida).
- Em `dias`, `tratados`, `recuperado` e `perdido` são acumulados. `em_risco` é a perda esperada dos casos ainda sem tratamento.
- `perdido` é o que a espera tirou: num atraso sem entrega, a chance de cancelar sobe pela tabela do desafio até o dia do tratamento, e a diferença sai de `recuperado`.
- `chance_media` (0 a 1) é a média da chance de cancelar no dia em que cada caso é tratado.
- `custo_acoes` é igual nos dois lados, porque as ações são as mesmas. `custo_ia_usd` é estimado ao preço do Haiku; `null` sem política nem análises.
- O primeiro dia aqui não é igual a `envio_automatico.recuperavel_hoje`: a corrida conta também quem já esperava resposta e o que só ficou registrado.

## GET /api/limites

O mesmo dia com outros limites de gasto sem aprovação, do menor para o maior. As decisões da IA são as mesmas em todos.

```json
{
  "limites": [{
    "teto_por_dia": 20000.0, "atual": true, "resolvidos": 0, "do_time": 0, "dias": 0, "horas_time": 0.0,
    "recuperado_dia1": 0.0, "gasto": 0.0
  }]
}
```

- `atual` marca o limite em uso, e essa linha é igual a `/api/corrida`. As outras são contas à parte, como se nada tivesse saído ainda.
- `resolvidos` inclui os alarmes falsos encerrados. `gasto` é o que sai sem aprovação.
- Os limites comparados ficam em `services/premissas.py`. Sem regras válidas, vem só a linha atual.

## GET /api/impacto

A fila do site contra a ordem de chegada, com as mesmas ações nos dois lados. `nossa_fila` e `ordem_chegada` são sem automação; os campos `com_envio` são **com** a automação, igual nas duas ordens.

```json
{
  "curva": [{ "dia": 1, "pedidos": 150, "nossa_fila": 0.0, "ordem_chegada": 0.0, "nossa_fila_com_envio": 0.0 }],
  "hoje_por_tipo": [{ "tipo": "extravio", "rotulo": "Extravio", "nossa_fila": 0, "ordem_chegada": 0 }],
  "cenarios": [{
    "nome": "Premissas padrão", "descricao": "...", "nossa_fila": 0.0, "ordem_chegada": 0.0, "ganho": 0.0,
    "nossa_fila_com_envio": 0.0, "ordem_chegada_com_envio": 0.0
  }],
  "comparacao": [{
    "ordem": "chegada", "rotulo": "Ordem de chegada",
    "sem_envio": { "tratativas": 150, "recuperavel": 0.0 }, "com_envio": { "tratativas": 0, "recuperavel": 0.0 }
  }]
}
```

- `curva` tem um ponto por dia de trabalho, com o valor acumulado. `pedidos` conta o lado sem automação.
- O último ponto de `nossa_fila_com_envio` não é igual ao de `nossa_fila`: ficam de fora o que não compensa enviar e quem já esperava resposta.
- `cenarios` mede de novo o valor com outras premissas, sem remontar a fila.

## GET /api/decisoes

```json
{
  "por_decisao": [{
    "codigo": "reenviar", "rotulo": "Reenviar o pedido", "requer_aprovacao": true,
    "quantidade": 0, "sem_aprovacao": 0, "valor_em_risco": 0.0, "valor_recuperavel": 0.0
  }],
  "por_tipo": [{
    "tipo": "atraso_entrega", "rotulo": "Atraso na entrega",
    "decisoes": [{ "codigo": "cobrar_transportadora", "quantidade": 0 }]
  }],
  "aprovacao": { "automatica": 0, "requer_aprovacao": 0, "liberada_pela_regra": 0 },
  "origem": { "regra": 0, "ia": 0 }
}
```

- `requer_aprovacao` é da ação, não do caso. `sem_aprovacao`: quantos daquela ação passaram nas travas e saíram sem aprovação.
- Os três grupos de `aprovacao` somam o total. `liberada_pela_regra` são as ações que gastam dinheiro e saíram sozinhas; o nome é antigo.
- `origem` conta quem escolheu a ação.

## GET /api/premissas

```json
{
  "premissas": [
    { "codigo": "cmv", "rotulo": "Custo da mercadoria", "valor": "24% do valor do pedido", "fonte": "desafio", "justificativa": "" }
  ]
}
```

`fonte` é `desafio` ou `nossa` (estimativa do projeto). Sem regras válidas, no lugar dos limites vem só `regras_indisponiveis`.

## A aprovação

Não passa pela API. Fica só no navegador de quem está usando (`localStorage`), porque o link é público e sem login. Aprovar não envia nada de verdade, e a tela diz isso. O caso aprovado sai de "Exceções em aberto" e aparece em "Exceções tratadas", com a opção de desfazer. O recusado continua em aberto.

## De onde vem o que a IA faz

Os scripts ficam em `backend/scripts/` e rodam com `uv run python -m scripts.<nome>`, dentro de `backend/`.

| Script | O que gera | Onde guarda |
| --- | --- | --- |
| `rodada` | Causas, política, plano e análises, uma vez por dia, mais o registro do envio simulado | os quatro arquivos abaixo e `rodada.json` |
| `investigar_padroes` | As maiores causas | `padroes.json` |
| `escrever_politica` | A política por grupo | `politica.json` |
| `planejar_dia` | O plano do dia do time | `plano.json` |
| `analisar_pedidos` | As análises individuais | `analises.json` e, só local, `relatorio_analises.md` |
| `gerar_leituras` | A leitura de cada resposta simulada do catálogo | `backend/repositories/gerado_ia/leituras_ia.json` |
| `redigir_briefing` | A redação do briefing, só com os totais | `backend/repositories/gerado_ia/briefing_ia.json` |
| `testar_reembolso` | Se a IA cairia em tentativas de arrancar um reembolso | nada, só imprime |

`investigar_lote` e `executar_agente` são de versões anteriores: o que o primeiro gera só aparece em caso sem decisão da IA, e o segundo está desligado.

Os arquivos sem pasta na tabela ficam em `dados/` ou, no site publicado, no Vercel Blob privado. O site só lê esses arquivos. O que ele grava lá são as marcas de `ao_vivo/`, uma por análise ao vivo, vazias e sem dizer quem pediu.

### A rodada diária

Perto das 8h de Brasília, o GitHub Actions ([rodada.yml](../.github/workflows/rodada.yml)) roda `python -m scripts.rodada --blob`, só com o Claude Haiku:

1. Investiga as causas e escreve a política, se os dados mudaram, e monta o plano do dia.
2. Analisa um a um os casos da lista de hoje e os que ficaram sem diretriz. Com `--casos N`, ou o campo do "Run workflow", segue pelo resto da fila até N casos. Pula o que já foi feito sobre os mesmos fatos.
3. Aplica as travas e registra o envio **simulado** do que passou com mensagem ou reembolso, sem repetir o que já tem registro.
4. Refaz o plano com o que sobrou para o time.

O terminal mostra só contagens, porque o log do repositório é público.
