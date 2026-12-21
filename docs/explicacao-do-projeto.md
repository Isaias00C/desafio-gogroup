# Explicação do projeto

> **Atualização de 21/12/2026.** A IA passou a ser o motor: ela escreve a política de cada grupo de casos, e a regra descrita nas seções 6, 7 e 9 virou só comparação. Os números daqui são da regra. O funcionamento atual está no [README](../README.md) e nas [regras do agente](../backend/agente/docs/regras-do-agente.md), seção 10.

O que o projeto faz, por que foi feito assim, de onde vem cada número e o que ainda é frágil.

Os resultados em reais foram calculados rodando o código atual sobre os dados do desafio. Os exemplos de conta usam pedidos inventados.

1. [O projeto em um minuto](#1-o-projeto-em-um-minuto)
2. [Como funciona, do CSV à tela](#2-como-funciona-do-csv-à-tela)
3. [Preparo dos dados](#3-preparo-dos-dados)
4. [As fórmulas](#4-as-fórmulas)
5. [Valores que nós inventamos](#5-valores-que-nós-inventamos)
6. [A escolha da ação e a fila](#6-a-escolha-da-ação-e-a-fila)
7. [Resultados](#7-resultados)
8. [Causas](#8-causas)
9. [O agente de IA](#9-o-agente-de-ia)
10. [Decisões de projeto](#10-decisões-de-projeto)
11. [Limitações e pontos fracos](#11-limitações-e-pontos-fracos)
12. [Onde mexer](#12-onde-mexer)

## 1. O projeto em um minuto

**Problema.** Há 2.000 pedidos com exceção (atraso, extravio, avaria, item faltante e outros) e o time trata 150 por dia, por ordem de chegada. São mais de 12 dias de trabalho, e a ordem decide quanto dinheiro se salva.

**Solução.** Para cada pedido, o código:

1. estima quanto a empresa perde se ninguém agir (**valor em risco**);
2. testa as ações possíveis e calcula quanto cada uma salva, já sem o custo dela (**valor recuperável**);
3. fica com a ação que mais salva;
4. ordena a fila por esse valor;
5. envia sozinho as mensagens que não dependem de aprovação (envio **simulado**). Os 150 primeiros do que sobra são os do time hoje.

Depois, um **agente de IA** pode investigar um pedido por vez. Ele consulta os dados, concorda ou não com a ação da regra e escreve a mensagem para o cliente ou a transportadora. Uma pessoa aprova o que envolve dinheiro.

**Resultado principal.** Com as nossas premissas, tratar os 150 primeiros da nossa fila recupera cerca de **R$ 8.335**. Os 150 mais antigos recuperariam **R$ 2.397**. São R$ 5.938 a mais no mesmo dia, com o mesmo time.

**Com o envio automático** ([seção 7](#com-o-envio-automático)), o primeiro dia passa de 150 para 643 tratativas (493 enviadas e 150 do time) e de R$ 8.335 para **R$ 14.002**.

> Esse número é uma estimativa. Ele depende de valores que nós escolhemos (seção 5). Nos cenários testados, vai de R$ 2.224 a R$ 18.592, e a nossa fila ganha em todos.

## 2. Como funciona, do CSV à tela

```
3 CSVs ─> pedidos.py ─> risco.py ─> decisao.py ─> fila.py ─> respostas.py ─> tela
          limpa e       perda e     escolhe       ordena     monta o JSON
          recalcula     opções      a ação        e compara
          prazos
                                                    │
                               pedido escolhido ────┴─> laco.py ─> validacao.py
                               pela pessoa              investiga  confere tudo
```

- **Backend:** Python com FastAPI. Lê os dados e calcula tudo uma vez, na primeira chamada, e mantém em memória.
- **Frontend:** React, Vite e TypeScript. Só mostra: nenhuma conta de risco acontece no navegador.
- **IA:** modelo `openai/gpt-oss-120b`, pelo Groq.
- **Publicação prevista:** Vercel, com front e back no mesmo projeto.

A tela tem uma barra de navegação com seis seções:

| Seção | Pergunta que responde |
| --- | --- |
| Visão geral | Como está o dia, em poucos números? |
| Exceções | O que o time trata hoje e por quê? Ao abrir um pedido, aparecem a conta, as opções e o agente |
| Em resolução | O que o sistema já enviou e espera resposta, e há quantos dias está atrasado? |
| Decisões | Que ações foram escolhidas, por quem, e quais precisam de aprovação? |
| Impacto | Quanto a nossa fila ganha, e o resultado se mantém se as premissas mudarem? |
| Causas | De onde vêm as exceções, e o que exige mudar o processo? |

## 3. Preparo dos dados

Os dados tinham três armadilhas.

### Linhas repetidas

O arquivo tem 2.042 linhas para 2.000 pedidos. Nas repetidas, só o `status` muda, e nada indica qual linha é a mais nova.

**Decisão nossa:** vale o status mais avançado, nesta ordem: aberta, em análise, aguardando o cliente, aguardando a transportadora. O status não entra na conta de risco, só na tela e no que a IA lê.

### Data prometida errada

O sistema soma o prazo em dias **corridos**, mas a regra do negócio é em dias **úteis**. Em 1.822 pedidos (91%), a data registrada é anterior à correta. Por isso, recalculamos:

```
data prometida = data do pedido + (1 dia de separação + prazo da transportadora), em dias úteis
```

O dia 1 é o primeiro dia útil depois do pedido. Sábado, domingo, 07/09 e 12/10 não contam.

*Exemplo:* pedido na sexta, 04/09, com prazo de 3 dias úteis. São 4 dias úteis a contar: 08, 09, 10 e 11/09, porque 07/09 é feriado. Data certa: **11/09**. O sistema registraria 08/09.

### Alarmes falsos

Com a data certa, 147 dos 497 pedidos abertos como atraso (30%) não estão atrasados. Eles têm risco zero e ficam **fora da fila**: seriam encerrados em lote, sem gastar as 150 tratativas. Saem dos dois lados da comparação, para não nos favorecer.

### Dias de atraso

```
atraso = dias úteis entre a data prometida correta e a entrega
         (ou até 30/09/2026, se o pedido não chegou)
```

Se a data já passou, o mínimo é 1. Quem tinha prazo na sexta e recebeu no sábado recebeu atrasado, mesmo sem dia útil no meio.

"Hoje" é sempre 30/09/2026, a data de referência do desafio.

## 4. As fórmulas

### 4.1 Valor em risco

É a **perda esperada**: cada prejuízo possível multiplicado pela chance de acontecer, se ninguém tratar o pedido.

```
valor em risco = cancelamento + reenvio + atendimento + recompra
```

| Parte | Fórmula | O que representa |
| --- | --- | --- |
| Cancelamento | `chance de desistir × valor afetado` | O cliente pede o dinheiro de volta |
| Reenvio | `(1 − chance de desistir) × custo de reenvio` | Quem não desiste exige o produto |
| Atendimento | `(chance de desistir + chance de reenvio) × R$ 9` | O contato que esse pedido geraria |
| Recompra | `chance de recompra × 50% × margem do ticket médio ÷ exceções do cliente` | Vendas futuras perdidas |

Cada peça:

- **Chance de desistir.** Para atraso e rastreio parado ainda não entregues, vem da tabela do desafio: 4% (1 a 2 dias), 10% (3 a 5), 22% (6 a 10) e 40% (mais de 10). Em atraso já entregue, é zero. Nos demais tipos, é **40%**, premissa nossa.
- **Valor afetado.** O pedido inteiro. Em item faltante e vazamento, um item só: `valor ÷ (itens + 1 se houver brinde)`.
- **Custo de reenvio.** `24% do valor afetado + frete da rota`. Só conta como perda em extravio, devolução, avaria, vazamento, item faltante e falha de personalização.
- **Margem.** `valor × (1 − 24%) − frete`, com mínimo de zero. É o que sobra de uma venda.
- **Ticket médio.** `receita acumulada ÷ número de pedidos` do cliente.
- **Chance de recompra.** 70% para quem tem receita acima de R$ 1.500 e 28% para os demais. Uma exceção mal resolvida corta essa chance pela metade, daí os 50%.
- **Divisão pelas exceções do cliente.** Ele só deixa de recomprar uma vez. Com três exceções, cada uma fica com um terço da perda.

**Por que não há contagem dupla:** reembolso e reenvio dividem os 100%. Se 40% desistem, só os outros 60% geram reenvio.

**Pagamento pendente é diferente.** O dinheiro nunca entrou, então não há reembolso. A perda é só a margem da venda:

```
valor em risco = 40% × margem do pedido
```

### 4.2 Valor recuperável

É o número que ordena a fila.

```
valor recuperável = eficácia da ação × valor em risco − custo da ação
```

**Eficácia** é a chance de a ação funcionar. O **custo** é pago sempre, mesmo quando ela falha, por isso o resultado pode ser negativo: tratar sairia mais caro do que deixar.

| Ação | Eficácia (nossa) | Custo | Precisa de aprovação |
| --- | --- | --- | --- |
| Reenviar | 80% | 24% do valor afetado + frete | sim |
| Refazer a personalização | 80% | 24% do valor afetado + frete | sim |
| Reembolsar | 80% | valor afetado | sim |
| Confirmar o endereço | 50% | R$ 9 | não |
| Avisar o cliente | 30% | R$ 9 | não |
| Lembrar do pagamento | 30% | R$ 9 | não |
| Cobrar a transportadora | 30% | zero | não |
| Encerrar alarme falso | 0% | zero | não |

### 4.3 Exemplo completo

Pedido inventado: R$ 200, frete de R$ 15, cliente comum com ticket médio de R$ 200 e só esta exceção. O produto chegou **avariado**.

| Parte | Conta | Valor |
| --- | --- | --- |
| Cancelamento | 40% × 200 | R$ 80,00 |
| Reenvio | 60% × (24% × 200 + 15) = 60% × 63 | R$ 37,80 |
| Atendimento | (40% + 60%) × 9 | R$ 9,00 |
| Recompra | 28% × 50% × (200 × 76% − 15) = 14% × 137 | R$ 19,18 |
| **Valor em risco** | | **R$ 145,98** |

Comparando as ações:

- Reenviar: 80% × 145,98 − 63 = **R$ 53,78** ← escolhida
- Reembolsar: 80% × 145,98 − 200 = **−R$ 83,22**

O mesmo pedido e o mesmo cliente, com outros problemas:

| Situação | Em risco | Melhor ação | Recuperável |
| --- | --- | --- | --- |
| Atraso de 7 dias úteis, não entregue | R$ 65,16 | Cobrar a transportadora | R$ 19,55 |
| Atraso de 12 dias úteis, não entregue | R$ 102,78 | Cobrar a transportadora (30,83), e não reenviar (19,22) | R$ 30,83 |
| Atraso, mas já entregue | R$ 19,18 | Avisar o cliente | −R$ 3,25 |
| Falta 1 item (3 itens + brinde) | R$ 64,38 | Reenviar o item (24,50), e não reembolsar (1,50) | R$ 24,50 |
| Pagamento pendente | R$ 54,80 | Lembrar do pagamento | R$ 7,44 |
| Endereço divergente | R$ 102,78 | Confirmar o endereço | R$ 42,39 |
| Ruptura | R$ 102,78 | Avisar o cliente | R$ 21,83 |

### 4.4 O que sai dessas fórmulas

- **Reenviar quase sempre ganha de reembolsar.** As duas têm a mesma eficácia, então vence a mais barata. Reembolsar só compensa quando o valor afetado é menor que `frete ÷ 0,76`. Com frete de R$ 15, abaixo de uns R$ 20.
- **Lembrar do pagamento só compensa em pedidos maiores.** A margem precisa passar de R$ 75. Com frete de R$ 15, o pedido precisa passar de uns R$ 118.
- **Avisar sobre um atraso já entregue** só compensa se a perda de recompra passar de R$ 30.
- **Em atraso acima de 10 dias,** reenviar só vence a cobrança se custar menos que metade do valor em risco. Isso acontece em 1 dos 141 casos.

## 5. Valores que nós inventamos

O desafio deu parte dos números. O resto é estimativa nossa, **sem dado que comprove**. Tudo está em `backend/services/premissas.py` e aparece na aba Impacto, marcado como "nossa" ou "desafio".

### 5.1 Vieram do desafio

Capacidade de 150 por dia, mercadoria a 24%, contato a R$ 9, tabela de cancelamento por atraso, recompra de 70% e 28%, corte de R$ 1.500, queda pela metade, regra de prazo e feriados.

### 5.2 Números arbitrários que mudam o resultado

A última coluna mostra o recuperável de hoje quando só aquele valor muda. A base é R$ 8.335.

| Valor | Padrão | Por que esse valor | Se mudar |
| --- | --- | --- | --- |
| Eficácia de reenviar, refazer e reembolsar | **80%** | Depende só da empresa, então deve funcionar quase sempre | 60% → R$ 4.215; 95% → R$ 11.424 |
| Desistência sem tratativa, fora dos atrasos | **40%** | É a maior faixa da tabela de atraso. Sem ação, esses problemas não se resolvem | 20% → R$ 4.936; 60% → R$ 11.733 |
| Recompras por cliente mantido | **1** | O desafio dá a chance, não o valor. Uma é a hipótese mais contida acima de zero | 0 → R$ 6.221; 2 → R$ 10.448 |
| Eficácia de cobrar, avisar e lembrar | **30%** | Depende da reação de terceiros | 15% → R$ 8.097; 50% → R$ 8.651 |
| Eficácia de confirmar o endereço | **50%** | Meio-termo: depende de o cliente responder | 30% → R$ 8.137; 70% → R$ 8.532 |

**As que mais pesam são os 80% e os 40%.** São as primeiras a validar com dados reais. Faz sentido: 134 dos 150 pedidos de hoje são reenvio ou refação, e 143 usam os 40%.

### 5.3 Hipóteses que não são um número

| Hipótese | Por quê | Efeito |
| --- | --- | --- |
| Item faltante e vazamento atingem um item só | Os dados não dizem quantos | Pode subestimar |
| Todos os itens do pedido valem o mesmo, e o brinde conta como um | Não há preço por item | Pode errar para os dois lados |
| Pedido entregue com atraso não gera cancelamento | O cliente já recebeu | Reduz o risco |
| Mais de 10 dias de atraso sem entrega é "provável extravio" | É a última faixa do desafio | Só libera a opção de reenviar |
| Reembolso e reenvio não descontam mercadoria que voltou | Não se sabe o estado dela | Pode superestimar o custo em devoluções |
| O tempo do time não é descontado | Toda tratativa leva os mesmos 12 minutos | Igual nos dois lados |
| O valor não muda com a espera | Simplificação | Afeta a curva depois do primeiro dia |
| Cobrar a transportadora custa zero | O desafio não dá esse custo | Favorece essa ação |
| A mensagem automática funciona tanto quanto a feita pelo time (30%, ou 50% no endereço) | É a mesma ação, sem dado que separe as duas | Pode superestimar o envio automático |
| O envio automático não gasta tempo do time | A mensagem sai sem revisão | Ignora o tempo de ler as respostas |

### 5.4 Números técnicos, também escolhidos por nós

Não afetam a conta em reais.

| Valor | Onde | Para quê |
| --- | --- | --- |
| 25 investigações por dia | `investigacoes.py` | Proteger a cota grátis do Groq, já que o link é público |
| 20 segundos entre investigações do mesmo IP | `investigacoes.py` | Evitar abuso |
| 6 chamadas ao modelo por investigação | `agente/laco.py` | Impedir que o agente rode sem parar |
| 55 segundos por investigação | `agente/laco.py` | Não deixar a tela esperando |
| 1 correção permitida | `agente/laco.py` | No segundo erro, a investigação falha |
| Temperatura 0,3, raciocínio médio, 2.500 tokens | `agente/cliente_groq.py` | Texto mais estável e resposta de tamanho limitado |
| 60 segundos para reler o Blob | `repositories/investigacoes_json.py` | Dividir resultados entre servidores sem gastar a cota |
| 900 caracteres no diagnóstico, 1.800 na mensagem | `agente/validacao.py` | Manter os textos curtos |

### 5.5 Os cenários

Para saber se o resultado depende de sorte nas premissas, refazemos a conta com outras. A fila **não é remontada**: mantemos a ordem e as ações escolhidas com as premissas padrão e medimos o valor com as novas. Remontar nos daria vantagem. A pergunta certa é "e se tivermos errado a estimativa?".

| Cenário | Nossa fila | Ordem de chegada | Ganho |
| --- | --- | --- | --- |
| Padrão | R$ 8.335 | R$ 2.397 | R$ 5.938 |
| Pessimista (eficácia de 60%, 30% e 15%, recompra sem valor) | R$ 2.224 | R$ 172 | R$ 2.052 |
| Otimista (desistência de 60%, eficácia de 95%, 70% e 50%, duas recompras) | R$ 18.592 | R$ 6.421 | R$ 12.171 |
| Menos desistências (20%) | R$ 4.936 | R$ 1.174 | R$ 3.762 |
| Sem recompra | R$ 6.221 | R$ 1.703 | R$ 4.519 |
| Mesma eficácia para tudo (50%) | R$ 2.471 | R$ 999 | R$ 1.473 |

**Como ler:** o valor exato é incerto, mas a conclusão de que a nossa ordem é melhor se mantém nos seis.

## 6. A escolha da ação e a fila

### Ações possíveis por problema

| Problema | Ações |
| --- | --- |
| Alarme falso | Encerrar |
| Atraso já entregue | Avisar o cliente |
| Atraso ou rastreio parado, até 10 dias | Cobrar a transportadora |
| Atraso ou rastreio parado, mais de 10 dias | Cobrar a transportadora ou reenviar |
| Extravio, devolução, avaria, vazamento, item faltante | Reenviar ou reembolsar |
| Falha de personalização | Refazer ou reembolsar |
| Ruptura | Avisar o cliente ou reembolsar |
| Endereço divergente | Confirmar o endereço |
| Pagamento pendente | Lembrar do pagamento |

A **regra** fica com a de maior valor recuperável. Em vários casos só existe uma, e aí não há escolha de fato.

### Ordem da fila

Do maior para o menor valor recuperável. Nos empates, valem o maior risco, a exceção mais antiga e o número do pedido.

**Por que valor recuperável, e não valor em risco?** O recurso escasso são as 150 tratativas, e todas levam o mesmo tempo. Um pedido pode ter muito risco e pouca chance de ser salvo. O que importa é quanto cada tratativa devolve.

### Envio automático

É uma **regra no código com textos prontos**, não é a IA. Nenhum e-mail sai de verdade.

Entram as quatro ações que não dependem de aprovação, quando o valor recuperável é maior que zero:

| Ação | Para quem | Vai para uma pessoa se o status já é |
| --- | --- | --- |
| Cobrar a transportadora | transportadora | aguardando a transportadora |
| Confirmar o endereço | cliente | aguardando o cliente |
| Avisar o cliente | cliente | aguardando o cliente |
| Lembrar do pagamento | cliente | aguardando o cliente |

Quem vai para uma pessoa já está esperando resposta, e repetir a mensagem não resolve. Reenviar, refazer e reembolsar continuam com o time.

A posição na fila não muda. A lista do time passa a ser os 150 primeiros entre os pedidos que não saíram no envio.

Na tela "Em resolução" não aparece valor em reais. O atraso, em dias úteis, tem uma cor por faixa: verde (1 a 2), amarelo (3 a 5), vermelho (6 a 10) e roxo (mais de 10). São as faixas da tabela de cancelamento do desafio.

## 7. Resultados

### A fila inteira

| Medida | Valor |
| --- | --- |
| Pedidos com exceção | 2.000, com R$ 220.161 pagos |
| Alarmes falsos | 147 |
| Pedidos na fila | 1.853, ou 12,4 dias de trabalho |
| Valor em risco | R$ 103.801 |
| Valor recuperável | R$ 28.227 (27% do risco) |

De onde vem o risco: cancelamento (R$ 56.447), reenvio (R$ 21.823), recompra (R$ 15.337) e atendimento (R$ 10.194).

### Os 150 de hoje

| Critério de ordem | Recupera |
| --- | --- |
| Nossa fila | **R$ 8.335** |
| Maior valor pago primeiro | R$ 6.439 |
| Ordem de chegada | R$ 2.397 |

- A regra simples de tratar primeiro os pedidos mais caros já chega perto. Sobre ela, o ganho é de R$ 1.896 (29%), e é justo dizer isso.
- As ações de hoje custam R$ 9.113, já descontados dos R$ 8.335. A empresa gasta para evitar uma perda maior.
- 134 dos 150 precisam de aprovação, porque são reenvios ou refações.
- Só 13 pedidos aparecem nas duas listas de 150.

### Ao longo dos dias

| Dias | Nossa fila | Ordem de chegada |
| --- | --- | --- |
| 1 | R$ 8.335 | R$ 2.397 |
| 3 | R$ 17.062 | R$ 7.605 |
| 5 | R$ 22.833 | R$ 12.243 |
| 10 | R$ 29.750 | R$ 22.907 |
| 13 | R$ 28.227 | R$ 28.227 |

As duas terminam iguais, porque no fim todos os pedidos foram tratados. O ganho está em recuperar **antes**.

A nossa curva **cai no fim** porque 290 pedidos têm valor negativo. Tratá-los custa R$ 1.581 a mais do que salva. São 179 avisos ao cliente, 104 lembretes de pagamento e 7 confirmações de endereço. Pela conta, seria melhor não tratá-los ou usar um canal mais barato que R$ 9.

### Com o envio automático

| Ordem | Sem envio | Com envio |
| --- | --- | --- |
| Ordem de chegada | R$ 2.397 | R$ 8.808 |
| Nossa fila | R$ 8.335 | **R$ 14.002** |

**Atenção: os R$ 14.002 são do primeiro dia.** Nele saem de uma vez todas as mensagens acumuladas na fila, e esse salto não se repete. Nos dias seguintes, só saem sozinhas as de exceções novas, que os dados não permitem prever.

| Acumulado até o dia | Nossa fila sem envio | Nossa fila com envio | Diferença |
| --- | --- | --- | --- |
| 1 | R$ 8.335 | R$ 14.002 | R$ 5.667 |
| 3 | R$ 17.062 | R$ 22.304 | R$ 5.242 |
| 5 | R$ 22.833 | R$ 27.314 | R$ 4.481 |
| 8 | R$ 28.178 | R$ 29.427 | R$ 1.248 |
| 13 | R$ 28.227 | R$ 28.227 | zero |

O envio **antecipa** a recuperação. Sem contar o que se perde com a espera, ele não aumenta o total da fila.

- **Sem envio** são 150 tratativas no dia. **Com envio** são 643: 493 automáticas (R$ 5.875) e 150 do time (R$ 8.126).
- Saem 268 cobranças, 102 pedidos de endereço, 93 avisos e 30 lembretes. Outros 104 ficam para uma pessoa.
- No primeiro dia, o tempo de pessoa dividido por todas as tratativas cai de 12 para 2,8 minutos. O time trabalha as mesmas horas, e cada tratativa feita por uma pessoa continua levando 12.
- O que sobra para o time cai de 12,4 para 9,1 dias de trabalho.
- A lista do time passa a ter 144 pedidos que precisam de aprovação (antes, 134).

Nos seis cenários, sempre em um dia:

| Cenário | Chegada sem | Chegada com | Nossa sem | Nossa com |
| --- | --- | --- | --- | --- |
| Padrão | R$ 2.397 | R$ 8.808 | R$ 8.335 | R$ 14.002 |
| Pessimista | R$ 172 | R$ 1.691 | R$ 2.224 | R$ 3.469 |
| Otimista | R$ 6.421 | R$ 22.813 | R$ 18.592 | R$ 33.858 |
| Menos desistências | R$ 1.174 | R$ 5.650 | R$ 4.936 | R$ 8.656 |
| Sem recompra | R$ 1.703 | R$ 6.443 | R$ 6.221 | R$ 10.400 |
| Mesma eficácia para tudo | R$ 999 | R$ 9.764 | R$ 2.471 | R$ 11.063 |

**Na curva dos dias,** a linha com envio fica abaixo da linha sem envio nos dias 9 a 12. Com os envios, o time chega antes aos pedidos de valor negativo do fim da fila. As duas terminam em R$ 28.227.

**A regra de quem vai para uma pessoa pesa muito no resultado:**

| Quem vai para uma pessoa | Envios | Recuperável no dia |
| --- | --- | --- |
| Só quem já espera o destinatário (**a atual**) | 493 | R$ 14.002 |
| Também os atrasos acima de 10 dias (provável extravio) | 384 | R$ 12.228 |
| Também os anteriores e os que estão em análise | 278 | R$ 11.102 |

## 8. Causas

As causas são **padrões que encontramos olhando os dados** e escrevemos à mão no código. Não há algoritmo que as descubra sozinho.

| Causa de processo | Casos do tipo | Em risco | O que fazer |
| --- | --- | --- | --- |
| Avarias com a Carga Norte | 98 de 186 (53%) | R$ 10.374 | Rever manuseio e embalagem |
| Itens faltantes no CD2, à noite | 210 de 278 (76%) | R$ 10.327 | Conferir antes de fechar a caixa |
| Atrasos da Rota Express no Nordeste | 317 de 519 (61%) | R$ 8.683 | Cobrar o contrato e dividir a região |
| Falhas na impressora IMP-02 | 77 de 130 (59%) | R$ 7.584 | Fazer manutenção |
| Vazamentos do APC-1067, lote L2607-B | 74 de 111 (67%) | R$ 4.118 | Bloquear o lote |
| Rupturas da Kokeshi | 59 de 121 (49%) | R$ 2.377 | Conferir o estoque |
| Data prometida em dias corridos | 147 de 497 (30%) | zero | Corrigir o sistema |

- **Mudança de processo:** 982 pedidos, R$ 43.463 em risco.
- **Caso a caso:** 1.018 pedidos, R$ 60.338. Inclui 510 que são de um tipo com causa conhecida, mas fora do padrão.

Cada pedido entra em uma causa só, para a soma não passar do total.

**Cuidado:** isso é concentração, não taxa de falha. Os dados só trazem pedidos com problema. Se a IMP-02 imprime mais da metade de tudo, ter 59% das falhas seria normal. Para afirmar que ela é pior, falta o total produzido por máquina.

A causa também gera um **alerta** na tela. Ao refazer uma peça, por exemplo, ele avisa para usar outra impressora.

## 9. O agente de IA

### O que ele faz

A pessoa abre um pedido e clica em "Investigar com IA". O agente:

1. recebe o número do pedido e os fatos já conferidos (entrega, prazo e atraso);
2. escolhe o que consultar, podendo consultar mais de uma vez;
3. registra decisão, diagnóstico, evidências, justificativa, confiança e mensagem pronta;
4. tem a resposta conferida pelo código. Se houver erro, recebe a lista de problemas e corrige uma vez.

| Consulta | O que traz |
| --- | --- |
| Pedido | Datas, status, produto e origem |
| Cliente | Histórico e outras exceções abertas |
| Transportadora | Prazo, frete, problemas na rota e alternativas |
| Casos parecidos | Quantos existem e onde se repetem |
| Causa | Padrão provável e cuidado a tomar |
| Opções | Ações possíveis, com custo e valor |

Pedido e opções são obrigatórias. A causa também é, antes de reenviar ou refazer, para não repetir o erro.

### O que ele acrescenta à regra

A regra só olha reais. O agente pesa o que a conta ignora: status, tempo em aberto, outras exceções do cliente e chance de repetir o erro. Pode discordar da regra, e então a tela mostra as duas opções lado a lado.

### O que ele não pode fazer

- **Inventar ações.** Só escolhe entre as já calculadas para o pedido.
- **Definir valores.** Custo e valor recuperável saem sempre do código.
- **Mudar a fila.** A posição e os números do resumo e do impacto continuam os da regra.
- **Enviar ou executar algo.** Ele deixa a mensagem pronta para uma pessoa revisar.

### O que o código confere

- Valores, datas e números citados existem no que foi consultado.
- O texto não contradiz os fatos, como dizer "não chegou" de um pedido entregue.
- A mensagem vai para o destinatário certo e cita o número do pedido.
- Não há link, telefone, nome inventado nem lacuna como `[nome]`.
- Ao cliente, não há promessa de prazo nem informação interna, como lote, impressora ou margem.
- Se a ação depende de aprovação, a mensagem não antecipa a solução. Só diz que está em análise.

Essa conferência usa padrões de texto. Pega os erros comuns, não todos, e por isso uma pessoa revisa.

### Resultados guardados

Cada investigação é salva, e abrir o pedido de novo não gasta cota. Ela deixa de valer se mudar a conta do pedido ou a versão do agente (`VERSAO`, hoje 5).

Se a IA falhar ou a cota acabar, a tela avisa e a recomendação da regra continua valendo.

### Vantagem do AI-first sobre a fila inicial

A fila inicial só ordena as exceções: cada uma ainda espera uma pessoa, a 150 por dia, e o fim da fila leva 12,4 dias úteis. A IA não tem esse teto. Ela analisa a fila inteira em horas, e a pessoa fica só com o que as travas barram. No Claude Haiku, um teste com 3 casos custou cerca de US$ 0,001 por caso, perto de US$ 2 para os 2.000. Analisar não é resolver: o envio é simulado e o que foi barrado ainda depende do time.

## 10. Decisões de projeto

| Decisão | Por quê | O que se perde |
| --- | --- | --- |
| Mensagens sem aprovação enviadas por regra, com texto pronto | Não dependem de aprovação nem da cota da IA | O texto não se adapta ao caso, e um erro chega ao cliente |
| Envio simulado | O link é público e sem login | Não prova que a mensagem chega |
| Regra para todos, IA sob demanda | A regra é imediata, grátis e explicável. Investigar 2.000 pedidos não cabe na cota | A maioria dos pedidos só tem a visão da regra |
| O código calcula, a IA interpreta | Modelos de linguagem erram contas | A IA não corrige uma conta ruim |
| Fila por valor recuperável | O limite é o número de tratativas | Pedidos pequenos esperam mais |
| Alarmes falsos fora da fila | Não exigem trabalho individual | Supõe que dá para encerrar em lote |
| Aprovação para reenviar, refazer e reembolsar | São as ações que gastam dinheiro | Uma etapa a mais |
| Aprovação só no navegador | O link é público e sem login | Não é compartilhada e não executa nada |
| Sem texto livre para a IA | Evita abuso e instruções maliciosas | Não dá para conversar com o agente |
| Groq com chamada HTTP direta | Grátis, com poucas dependências. O modelo muda por variável de ambiente | Os limites do plano grátis |
| CSV em memória, sem banco | São 2.000 linhas que não mudam | Não serve para dados ao vivo |
| Dados fora do Git, em Vercel Blob privado | O desafio proíbe compartilhar, e o repositório é público | Um passo a mais para publicar |
| `customer_id` fora da API | O link é aberto a qualquer um | Nada relevante |
| Filtros e aba na URL | Permite mandar o link de uma visão | Nada relevante |
| Premissas e cenários na tela | Quem avalia pode questionar | Expõe as incertezas, de propósito |

A API está descrita em [api.md](api.md). O backend tem 227 testes, e todos passam. O front não tem testes automáticos.

## 11. Limitações e pontos fracos

Em ordem de importância, com o que responder se alguém perguntar.

1. **A eficácia é chute.** Nada nos dados diz se uma tratativa funciona. *Resposta:* a ordem ganha nos seis cenários, e o próximo passo seria medir a eficácia real com o time.
2. **O ganho mede só a ordem.** A comparação supõe as nossas ações nos dois lados e troca apenas a ordem. Não sabemos que ações o time escolhe hoje, então não dá para medir esse efeito.
3. **Os 40% vêm de outro contexto.** A faixa é de atraso acima de 10 dias, e a aplicamos a avaria, extravio e outros.
4. **O valor não piora com a espera.** Um atraso de 2 dias vira 5, e a chance de cancelamento sobe de 4% para 10%. A fila não antecipa isso. Na prática, deveria ser recalculada todo dia.
5. **A fila não olha a idade do pedido.** Casos de valor baixo podem nunca ser tratados. Um prazo máximo de espera resolveria.
6. **O total recuperável inclui ações que dão prejuízo.** Sem os 290 negativos, seria R$ 29.808, e não R$ 28.227.
7. **As causas são fixas no código.** Um lote com defeito novo não aparece sozinho.
8. **A confiança da IA é declarada por ela mesma.** Não é uma medida de acerto.
9. **Investigações que falham também gastam a cota diária,** porque o uso é contado antes da chamada.
10. **Com vários servidores no Vercel,** o limite por IP vale em cada um separadamente, e duas gravações simultâneas no Blob podem perder uma investigação.

11. **O envio automático supõe que ninguém precisa ler as respostas.** É a premissa mais frágil dos R$ 14.002, ainda mais com o cliente respondendo sobre endereço e pagamento. *Resposta:* é um teto, e o próximo passo seria medir o tempo de acompanhar cada resposta.

## 12. Onde mexer

| Para mudar | Arquivo |
| --- | --- |
| Premissas e cenários | `backend/services/premissas.py` |
| Fórmulas e ações possíveis | `backend/services/risco.py` |
| Prazos, feriados e data de "hoje" | `backend/services/prazos.py` |
| Leitura e limpeza dos dados | `backend/repositories/armazenamento.py` e `backend/services/pedidos.py` |
| Escolha da ação e quais exigem aprovação | `backend/services/decisao.py` |
| Ordem da fila e comparações | `backend/services/fila.py` |
| Envio automático: quem sai sozinho e o texto | `backend/services/envio_automatico.py` |
| Causas e alertas | `backend/services/causas.py` |
| Instruções do agente (suba a `VERSAO`) e limites | `backend/agente/instrucoes.py` e `backend/agente/laco.py` |
| O que o agente pode consultar | `backend/agente/consultas.py` |
| Conferência das respostas da IA | `backend/agente/validacao.py` e `backend/agente/fatos.py` |
| Cota, gravação e reuso das investigações | `backend/services/investigacoes.py` e `backend/repositories/investigacoes_json.py` |
| Abas da tela | `frontend/src/abas/` |

Ao mudar uma premissa, os números das seções 4, 5, 7 e 8 deste documento ficam desatualizados. A tela se atualiza quando o backend reinicia.

## Glossário

| Termo | Significado |
| --- | --- |
| Exceção | Pedido que saiu do fluxo normal |
| Tratativa | O trabalho de resolver uma exceção |
| Valor em risco | Perda esperada se ninguém agir |
| Valor recuperável | Parte da perda que a ação evita, já sem o custo dela |
| Eficácia | Chance de a ação funcionar |
| Alarme falso | Pedido aberto como atraso, mas no prazo |
| CMV | Custo da mercadoria: 24% do valor |
| Margem | O que sobra da venda sem mercadoria e frete |
| Ticket médio | Valor médio dos pedidos de um cliente |
| Ruptura | Produto vendido sem haver estoque |
| SLA | Prazo contratado com a transportadora |
