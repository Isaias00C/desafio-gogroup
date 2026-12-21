# Explicação do projeto

O que o projeto faz, por que foi feito assim, de onde vem cada número e o que ainda é frágil.

Os resultados foram medidos em **21/12/2026**, sobre os dados do desafio. Eles mudam um pouco quando a IA roda de novo: os de agora estão no [site](https://desafio-gogroup-nine.vercel.app). Os exemplos de conta usam pedidos inventados.

1. [O projeto em um minuto](#1-o-projeto-em-um-minuto)
2. [Como funciona, do CSV à tela](#2-como-funciona-do-csv-à-tela)
3. [Preparo dos dados](#3-preparo-dos-dados)
4. [As fórmulas](#4-as-fórmulas)
5. [Valores que nós inventamos](#5-valores-que-nós-inventamos)
6. [A decisão e a fila](#6-a-decisão-e-a-fila)
7. [Resultados](#7-resultados)
8. [Causas](#8-causas)
9. [O agente de IA](#9-o-agente-de-ia)
10. [Decisões de projeto](#10-decisões-de-projeto)
11. [Limitações e pontos fracos](#11-limitações-e-pontos-fracos)
12. [Onde mexer](#12-onde-mexer)

## 1. O projeto em um minuto

**Problema.** Há 2.000 pedidos com exceção (atraso, extravio, avaria, item faltante e outros), e o time trata 150 por dia, por ordem de chegada. São mais de 12 dias de trabalho, e a ordem decide quanto dinheiro se salva.

**Solução.** A IA é o motor, e o código é o limite:

1. a IA **investiga** os dados e aponta as maiores causas;
2. escreve a **política da operação**: para cada grupo de casos, o que fazer, com que cuidado, quem trata e o e-mail;
3. **analisa um a um** os casos da lista de hoje;
4. o código aplica a política a cada pedido, faz as contas e **barra** o que passa dos limites de dinheiro;
5. o que passa, a IA faz, com envio **simulado**. O resto vai para uma pessoa, já com a recomendação.

**Resultado principal.** A fila zera em **3 dias, em vez de 13**, com um quinto das horas do time. No primeiro dia, a recuperação passa de R$ 2.371 para **R$ 23.782**.

> Os valores em reais são estimativas e dependem de números que nós escolhemos (seção 5). Os dias e as horas dependem dos limites do que a IA pode fazer sozinha, que também são nossos.

## 2. Como funciona, do CSV à tela

```
3 CSVs ─> pedidos.py ─> risco.py ─> fila_da_ia.py ─> travas.py ─> respostas.py ─> tela
          limpa e       perda e     aplica a         barra o que   monta o JSON
          recalcula     valor de    decisão da IA    passa dos
          prazos        cada ação        ▲           limites
                                         │
             rodada diária ──────────────┘
             causas ─> política ─> plano do dia ─> análises, um a um
```

- **Backend:** Python com FastAPI. Lê os dados, calcula e mantém em memória. **Não chama o modelo:** só lê o que a IA já gravou.
- **IA:** `claude-haiku-5-5` na rodada diária. Nos scripts rodados na máquina, `openai/gpt-oss-120b`, pelo Groq (grátis), e o Haiku quando a cota do dia acaba. As chamadas passam pelo LangChain.
- **Frontend:** React, Vite e TypeScript. Só mostra: nenhuma conta de risco acontece no navegador.
- **Publicação:** Vercel, com front e back no mesmo projeto. Os CSVs e o que a IA gravou ficam num Vercel Blob privado.

A tela tem dois perfis, que só mudam as abas:

| Perfil | Aba | Pergunta que responde |
| --- | --- | --- |
| Operador | Exceções em aberto | O que eu trato hoje, por quê, e o que a IA recomenda? |
| Operador | Exceções tratadas | O que a IA já fez, e com que e-mail? |
| Gestão | Briefing | Como está o dia, em poucas frases? |
| Gestão | Política da IA | O que a IA decidiu para cada grupo, e quanto isso ganha da regra? |
| Gestão | Resultados | Em quanto tempo a fila zera, e quanto se recupera? Traz também as premissas |
| Gestão | Decisões | Quantos casos em cada ação? |
| Gestão | Causas de exceção | De onde vêm os problemas, e o que mudar no processo? |

## 3. Preparo dos dados

Os dados tinham três armadilhas.

### Linhas repetidas

O arquivo tem 2.042 linhas para 2.000 pedidos. Nas repetidas, só o `status` muda, e nada indica qual linha é a mais nova.

**Decisão nossa:** vale o status mais avançado, nesta ordem: aberta, em análise, aguardando o cliente, aguardando a transportadora. O status não entra na conta de risco, mas pesa em quem trata: um pedido em análise fica com a pessoa que já cuida dele, e quem espera resposta não recebe outra mensagem.

### Data prometida errada

O sistema soma o prazo em dias **corridos**, mas a regra do negócio é em dias **úteis**. Em 1.822 pedidos (91%), a data registrada é anterior à correta. Por isso, recalculamos:

```
data prometida = data do pedido + (1 dia de separação + prazo da transportadora), em dias úteis
```

O dia 1 é o primeiro dia útil depois do pedido. Sábado, domingo, 07/09 e 12/10 não contam.

*Exemplo:* pedido na sexta, 04/09, com prazo de 3 dias úteis. São 4 dias úteis a contar: 08, 09, 10 e 11/09, porque 07/09 é feriado. Data certa: **11/09**. O sistema registraria 08/09.

### Alarmes falsos

Com a data certa, 147 dos 497 pedidos abertos como atraso (30%) não estão atrasados. Eles têm risco zero e saem da fila quando a IA confirma, sem gastar as 150 tratativas. Saem dos dois lados da comparação, para não nos favorecer.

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

Compara as ações de um pedido e ordena os casos de mesmo esforço na fila.

```
valor recuperável = eficácia da ação × valor em risco − custo da ação
```

**Eficácia** é a chance de a ação funcionar. O **custo** é pago sempre, mesmo quando ela falha, por isso o resultado pode ser negativo: tratar sairia mais caro do que deixar.

| Ação | Eficácia (nossa) | Custo | Gasta dinheiro da empresa |
| --- | --- | --- | --- |
| Reenviar | 80% | 24% do valor afetado + frete | sim |
| Refazer a personalização | 80% | 24% do valor afetado + frete | sim |
| Reembolsar | 80% | valor afetado | sim |
| Confirmar o endereço | 50% | R$ 9 | não |
| Avisar o cliente | 30% | R$ 9 | não |
| Lembrar do pagamento | 30% | R$ 9 | não |
| Cobrar a transportadora | 30% | zero | não |
| Encerrar alarme falso | 0% | zero | não |

"Não" quer dizer que o único gasto é o contato. As outras saem sozinhas só dentro dos limites da [seção 6](#6-a-decisão-e-a-fila). Quando a política manda enviar por outra transportadora, o custo passa a usar o frete dela.

### 4.3 Exemplo completo

Pedido inventado: R$ 200, frete de R$ 15, cliente comum com ticket médio de R$ 200 e só esta exceção. O produto chegou **avariado**.

| Parte | Conta | Valor |
| --- | --- | --- |
| Cancelamento | 40% × 200 | R$ 80,00 |
| Reenvio | 60% × (24% × 200 + 15) = 60% × 63 | R$ 37,80 |
| Atendimento | (40% + 60%) × 9 | R$ 9,00 |
| Recompra | 28% × 50% × (200 × 76% − 15) = 14% × 137 | R$ 19,18 |
| **Valor em risco** | | **R$ 145,98** |

Comparando as ações. A seta marca a de maior valor, que é a que a regra escolheria:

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

O desafio deu parte dos números. O resto é estimativa nossa, **sem dado que comprove**. As contas estão em `backend/services/premissas.py`, os limites de gasto em [regras-do-agente.md](../backend/agente/docs/regras-do-agente.md), e a aba Resultados mostra tudo.

### 5.1 Vieram do desafio

Capacidade de 150 por dia, 12 minutos por tratativa, mercadoria a 24%, contato a R$ 9, tabela de cancelamento por atraso, recompra de 70% e 28%, corte de R$ 1.500, queda pela metade, regra de prazo e feriados.

### 5.2 Números arbitrários que mudam o resultado

A última coluna mostra o recuperado hoje pelo agente mais o time quando só aquele valor muda. A base é R$ 24.051.

| Valor | Padrão | Por que esse valor | Se mudar |
| --- | --- | --- | --- |
| Eficácia de reenviar, refazer e reembolsar | **80%** | Depende só da empresa, então deve funcionar quase sempre | 60% → R$ 12.446; 95% → R$ 32.755 |
| Desistência sem tratativa, fora dos atrasos | **40%** | É a maior faixa da tabela de atraso. Sem ação, esses problemas não se resolvem | 20% → R$ 15.608; 60% → R$ 32.495 |
| Recompras por cliente mantido | **1** | O desafio dá a chance, não o valor. Uma é a hipótese mais contida acima de zero | 0 → R$ 16.867; 2 → R$ 31.235 |
| Eficácia de cobrar, avisar e lembrar | **30%** | Depende da reação de terceiros | 15% → R$ 21.437; 50% → R$ 27.538 |
| Eficácia de confirmar o endereço | **50%** | Meio-termo: depende de o cliente responder | 30% → R$ 22.925; 70% → R$ 25.177 |

**As que mais pesam são os 80% e os 40%.** São as primeiras a validar com dados reais.

Os limites do que a IA faz sozinha também são nossos: R$ 60 por reenvio ou refação, R$ 30 por reembolso, R$ 150 de valor em risco e R$ 20.000 por dia. O teto do dia é o que mais muda o resultado, e a seção 7 compara três valores. O dia é o dos dados, 30/09/2026: o teto não recomeça com o calendário.

### 5.3 Hipóteses que não são um número

| Hipótese | Por quê | Efeito |
| --- | --- | --- |
| Item faltante e vazamento atingem um item só | Os dados não dizem quantos | Pode subestimar |
| Todos os itens do pedido valem o mesmo, e o brinde conta como um | Não há preço por item | Pode errar para os dois lados |
| Pedido entregue com atraso não gera cancelamento | O cliente já recebeu | Reduz o risco |
| Mais de 10 dias de atraso sem entrega é "provável extravio" | É a última faixa do desafio | Só libera a opção de reenviar |
| Reembolso e reenvio não descontam mercadoria que voltou | Não se sabe o estado dela | Pode superestimar o custo em devoluções |
| O tempo do time não é descontado | Toda tratativa leva os mesmos 12 minutos | Igual nos dois lados |
| A espera só pesa nos atrasos sem entrega | É onde a tabela do desafio muda com os dias | Subestima a perda nos outros problemas |
| Cobrar a transportadora custa zero | O desafio não dá esse custo | Favorece essa ação |
| A mensagem automática funciona tanto quanto a feita pelo time | É a mesma ação, sem dado que separe as duas | Pode superestimar o envio automático |
| O envio automático não gasta tempo do time | A mensagem sai sem revisão | Ignora o tempo de conferir as respostas |
| O problema registrado no pedido basta como prova | Os dados não dizem quem registrou nem se há foto | Um reenvio pode sair sem necessidade |
| O cuidado certo evita a repetição do problema | Não há dado do que aconteceu depois de um reenvio | Favorece a política da IA no placar |

### 5.4 Números técnicos, também escolhidos por nós

Não entram na conta em reais.

| Valor | Onde | Para quê |
| --- | --- | --- |
| US$ 3 por execução no Claude | `services/premissas.py` | Limitar o gasto |
| 10 chamadas na investigação das causas e 6 por tipo de problema na política | `agente/padroes.py` e `agente/politica.py` | Impedir que o agente rode sem parar |
| 2 rodadas de consulta e 2 tentativas por análise | `agente/analise.py` | O mesmo, por pedido |
| 2 cuidados por grupo, no máximo | `services/politica.py` | Cuidado dá trabalho a quem executa |
| Plano do dia vale se recuperar 90% da ordem padrão | `services/premissas.py` | Deixar a IA pesar a espera do cliente sem perder muito dinheiro |
| 30 vagas por dia para atrasos acima de 10 dias úteis | `services/premissas.py` | Não deixar os casos antigos e baratos para o fim. Custa R$ 76 no primeiro dia |

### 5.5 Os cenários

Para saber se o resultado depende de sorte nas premissas, refazemos a conta com outras. A fila **não é remontada**: mantemos a ordem e as ações escolhidas com as premissas padrão. A pergunta é "e se tivermos errado a estimativa?".

Recuperado no primeiro dia:

| Cenário | Ordem de chegada, só o time | Ordem de chegada + automação | Agente + time |
| --- | --- | --- | --- |
| Padrão | R$ 2.371 | R$ 21.742 | R$ 24.051 |
| Pessimista (eficácia de 60%, 30% e 15%, recompra sem valor) | R$ 147 | R$ 2.674 | R$ 3.648 |
| Otimista (desistência de 60%, eficácia de 95%, 70% e 50%, duas recompras) | R$ 6.395 | R$ 52.257 | R$ 57.183 |
| Menos desistências (20%) | R$ 1.149 | R$ 14.531 | R$ 15.608 |
| Sem recompra | R$ 1.677 | R$ 14.752 | R$ 16.867 |
| Mesma eficácia para tudo (50%) | R$ 973 | R$ 9.500 | R$ 10.130 |

**Como ler:** o valor exato é incerto, mas a nossa solução ganha nos seis. A maior parte do ganho vem da automação, e a ordem da fila soma o resto.

**Por que aqui o padrão é R$ 24.051, e na corrida (seção 7) é R$ 23.782?** A corrida conta também quem já esperava resposta e as mensagens que não compensam. Aqui, eles ficam de fora.

## 6. A decisão e a fila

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

O código calcula as opções. **A IA escolhe entre elas e não cria outras.** Em vários casos só existe uma, e aí a decisão dela é o cuidado, quem trata e o texto.

### Quem decide

1. **A política do grupo.** Um grupo junta os casos com o mesmo problema, a mesma situação e a mesma causa. São 37 grupos, e a política cobre os 2.000 pedidos.
2. **A análise do pedido,** quando existe, vale mais que a política. Em 21/12/2026, 84 pedidos eram decididos por ela.
3. **As travas do código** dizem se a decisão sai sozinha ou se vai para uma pessoa.

Um caso sem decisão da IA fica parado. **A regra não entra no lugar dela:** a ação de maior valor recuperável, que antes decidia, hoje só serve de comparação.

### O que sai sozinho

O que passa nas travas. As principais, com todas em [regras-do-agente.md](../backend/agente/docs/regras-do-agente.md):

- valor em risco até R$ 150;
- reenvio ou refação até R$ 60, reembolso até R$ 30 e R$ 20.000 por dia no total;
- pedido que ninguém está analisando;
- confiança média ou alta, e texto aprovado na conferência.

Quem já esperava resposta não recebe outra mensagem: o agente só acompanha. Lembrete de pagamento e aviso de atraso já entregue que custam mais do que salvam ficam só registrados.

### A ordem da lista do time

1. **Até 30 vagas para os maiores atrasos** sem entrega, acima de 10 dias úteis, mesmo com pouco a recuperar.
2. **O plano do dia da IA.** Ela divide as outras vagas entre os tipos de problema, na ordem que escolher, com o motivo de cada parte.
3. **O resto:** os casos simples primeiro e, entre eles, os que mais recuperam.

**Por que valor recuperável, e não valor em risco?** O recurso escasso são as 150 tratativas, e todas levam o mesmo tempo. Um pedido pode ter muito risco e pouca chance de ser salvo.

## 7. Resultados

### A fila inteira

| Medida | Valor |
| --- | --- |
| Pedidos com exceção | 2.000, com R$ 220.161 pagos |
| Alarmes falsos | 147 |
| Pedidos na fila | 1.853, ou 12,4 dias de trabalho |
| Valor em risco | R$ 103.801 |

De onde vem o risco: cancelamento (R$ 56.447), reenvio (R$ 21.823), recompra (R$ 15.337) e atendimento (R$ 10.194).

### Até zerar a fila

Os dois lados usam as mesmas ações. O que muda é a ordem, a automação e o tempo.

| | Ordem de chegada | Agente de IA + time |
| --- | --- | --- |
| Dias para zerar | 13 | 3 |
| Horas do time | 371 | 77 |
| Espera média de um caso | 5,7 dias | 0,2 dia |
| Atrasos longos tratados no primeiro dia, de 515 | 91 | 484 |
| Clientes de alto valor atendidos no primeiro dia, de 113 | 9 | 106 |
| Chance média de cancelar quando o caso é tratado | 36,4% | 33,5% |
| Custo da IA | zero | US$ 0,21 |

| Recuperado até o dia | Ordem de chegada | Agente de IA + time |
| --- | --- | --- |
| 1 | R$ 2.371 | R$ 23.782 |
| 2 | R$ 5.097 | R$ 27.231 |
| 3 | R$ 7.564 | R$ 27.916 |
| 6 | R$ 14.279 | R$ 27.916 |
| 13 | R$ 26.306 | R$ 27.916 |
| Perdido pela espera | R$ 1.610 | R$ 0 |

**O ganho está no tempo.** O total muda pouco, porque no fim os dois lados tratam a fila inteira. O salto do primeiro dia não se repete: nele sai de uma vez tudo o que estava acumulado.

### O que a IA fez com os 2.000 pedidos

| Desfecho | Casos |
| --- | --- |
| E-mail ou reembolso (envio simulado) | 1.099 |
| Só registro: a mensagem custaria mais do que salva | 256 |
| Alarme falso encerrado | 147 |
| Já esperava resposta: o agente acompanha | 111 |
| **Sem precisar de uma pessoa** | **1.613** |
| **Para o time, com a recomendação da IA** | **387** |

Por que os 387 vão para o time, pela primeira trava de cada caso: pedido em análise (156), lote bloqueado (70), valor em risco alto (53), custo acima do limite (42), teto do dia (34) e outros motivos (32).

### Quanto a IA pode gastar sozinha

As decisões são as mesmas em todas as linhas. Muda só a soma do que sai sem aprovação:

| Limite por dia | A IA resolve | Vão para o time | Dias para zerar | Horas do time | Recuperado no primeiro dia |
| --- | --- | --- | --- | --- | --- |
| R$ 5.000 | 1.132 | 868 | 6 | 174 | R$ 15.197 |
| R$ 10.000 | 1.257 | 743 | 5 | 149 | R$ 18.207 |
| **R$ 20.000 (em uso)** | **1.613** | **387** | **3** | **77** | **R$ 23.782** |

- **É o que mais muda os dias e as horas.** Com R$ 5.000, a maior parte da lista do time são casos que a IA já decidiu e que só esperam uma aprovação.
- **O gasto das ações é o mesmo.** Tratar a fila inteira custa R$ 41.024 com qualquer limite: muda quem aprova.
- **O preço é o risco.** Com R$ 20.000, um erro repetido da IA custa mais antes de alguém ver. As outras travas continuam.

### A IA contra a regra

O valor recuperado se a fila inteira fosse tratada de uma vez, conforme a chance de o mesmo problema se repetir num reenvio:

| Chance de repetir | Só a regra | Regra com cuidados escritos à mão | Política da IA |
| --- | --- | --- | --- |
| 0% | R$ 28.227 | R$ 28.227 | R$ 27.994 |
| 10% | R$ 25.809 | R$ 26.739 | R$ 27.994 |
| 30% | R$ 20.974 | R$ 23.764 | R$ 27.994 |
| 50% | R$ 16.138 | R$ 20.788 | R$ 27.994 |

- A política passa a regra quando o problema se repete em 1% dos casos, e a regra com cuidados, em 1,6%.
- Ela escolhe outra ação em 73 casos e põe um cuidado em 522.
- **Se nada se repete, ela recupera um pouco menos,** porque o cuidado custa. E uma regra com os mesmos cuidados empataria: o mérito da IA é achá-los sozinha.
- Os dados não dizem quanto um problema se repete. Por isso a tabela mostra várias chances.

## 8. Causas

O agente cruza os dados e aponta as 5 maiores causas. O código confere cada uma, recusa o que não se concentra e soma o valor em risco.

| Causa | Problema | Casos do tipo | Em risco |
| --- | --- | --- | --- |
| Transportadora Carga Norte | Avaria no transporte | 98 de 186 (53%) | R$ 10.374 |
| CD2, turno da noite | Item faltante | 210 de 278 (76%) | R$ 10.327 |
| Rota Express no Nordeste | Atraso na entrega | 216 de 350 (62%) | R$ 4.279 |
| Impressora IMP-02 | Falha de personalização | 77 de 130 (59%) | R$ 7.584 |
| Lote L2607-B | Vazamento de produto | 77 de 111 (69%) | R$ 4.283 |

- **As cinco causas:** 678 pedidos, R$ 36.847 em risco. São as que pedem mudança de processo.
- **O resto da fila:** 1.322 pedidos, R$ 66.954.

Cada pedido entra em uma causa só, para a soma não passar do total. A causa forma os grupos da política: é por isso que o reenvio de uma avaria da Carga Norte sai por outra transportadora.

**Cuidado:** isso é concentração, não taxa de falha. Os dados só trazem pedidos com problema. Se a IMP-02 imprime mais da metade de tudo, ter 59% das falhas seria normal. Para afirmar que ela é pior, falta o total produzido por máquina.

Existe também uma lista de causas escrita à mão, em `services/causas.py`. Ela não aparece na tela nem vai para a IA que escreve a política. Serve de gabarito no placar e gera um alerta na análise individual.

## 9. O agente de IA

### O que ele faz

| Trabalho | Quando | O que recebe | O que entrega |
| --- | --- | --- | --- |
| Investigar as causas | Quando os dados mudam | Totais de qualquer cruzamento que pedir | Até 5 causas, com hipótese, ação e responsável |
| Escrever a política | Depois das causas | Totais de cada grupo e simulações | Ação, cuidados, quem trata, motivo e e-mail de cada grupo |
| Montar o plano do dia | Todo dia | Totais por tipo de problema | Vagas de cada frente, na ordem, com o motivo |
| Analisar um pedido | Todo dia, na lista de hoje, ou quantos casos forem pedidos na rodada | Os fatos do pedido e, se pedir, a rota, os casos parecidos e a causa | Diagnóstico, ação, confiança, esforço e e-mail |
| Ler respostas | Uma vez por resposta do catálogo | O texto recebido (simulado) | O que a resposta diz e o próximo passo |
| Redigir o briefing | Quando o script é rodado | Totais | O destaque da gestão e o do operador |

No caso aberto, o botão **Analisar este caso agora** roda a análise de um pedido na hora e mostra cada passo. Ela não é gravada: a fila só muda com a rodada diária.

Ele pode passar um caso para uma pessoa por conta própria. O que acontece depois da primeira mensagem está em [agente-acompanhamento.md](agente-acompanhamento.md).

### O que ele não pode fazer

- **Inventar ações.** Só escolhe entre as calculadas para o pedido.
- **Definir valores.** Custo, risco e valor recuperável saem sempre do código.
- **Passar de um limite.** As travas vêm depois da decisão dele.
- **Mandar um e-mail de verdade.** Todo envio é simulado.

### O que o código confere

- Valores, datas e números citados existem no que foi consultado.
- O texto não contradiz os fatos, como dizer "não chegou" de um pedido entregue.
- A mensagem vai para o destinatário certo e cita o número do pedido.
- Não há link, telefone, nome inventado nem lacuna sem preencher.
- Ao cliente, não há promessa de prazo nem informação interna, como lote, impressora ou margem.
- O e-mail da política é conferido em todos os pedidos do grupo antes de valer.
- Se a IA registra uma escolha pior do que outra que ela mesma testou, é avisada uma vez. Se insistir, vale a dela.

Essa conferência usa padrões de texto. Pega os erros comuns, não todos. Resposta reprovada ganha uma segunda chance; na segunda falha, o caso segue a política ou vai para uma pessoa.

### Quando a IA falha

O site não depende dela para funcionar: mostra o que já foi gravado. Só a análise ao vivo, que é a pedido, para. Se a rodada parar no meio, valem as causas, a política e as análises anteriores. Uma análise deixa de valer quando mudam os fatos do pedido ou a versão das instruções.

### Quanto custa

A política dos 2.000 pedidos custou US$ 0,05 no Haiku. Com as análises individuais guardadas, são US$ 0,21. Uma análise individual gasta cerca de 9.000 tokens, e por isso a fila inteira não passa caso a caso.

## 10. Decisões de projeto

| Decisão | Por quê | O que se perde |
| --- | --- | --- |
| A IA decide por grupo, e não só por pedido | Cobre a fila inteira por centavos e com uma decisão coerente para casos iguais | Um detalhe do pedido só pesa na análise individual |
| Sem decisão da IA, o caso espera | A regra não disfarça uma falha da IA | Se a política faltar, a fila para |
| O código calcula, a IA decide | Modelos de linguagem erram contas | A IA não corrige uma conta ruim |
| Limites de dinheiro no código, num arquivo de texto | Quem cuida da operação pode ler e mudar | Um caso bom pode parar num limite |
| Envio simulado | O link é público e sem login | Não prova que a mensagem chega |
| O site não chama o modelo | Abrir a página não gasta nada nem depende de um serviço de fora | A decisão é da última rodada, não do instante |
| Claude Haiku na rodada, Groq nos testes | Um modelo só decide o que o site mostra; o Groq é grátis para testar | A rodada custa alguns centavos |
| Aprovação só no navegador | O link é público e sem login | Não é compartilhada e não executa nada |
| Sem texto livre para a IA | Evita abuso e instruções maliciosas | Não dá para conversar com o agente |
| CSV em memória, sem banco | São 2.000 linhas que não mudam | Não serve para dados ao vivo |
| Dados fora do Git, em Vercel Blob privado | O desafio proíbe compartilhar, e o repositório é público | Um passo a mais para publicar |
| Código do cliente e total de compras fora da API | O link é aberto a qualquer um | Nada relevante |
| Premissas e cenários na tela | Quem avalia pode questionar | Expõe as incertezas, de propósito |

A API está descrita em [api.md](api.md). O backend tem 650 testes. O front não tem testes automáticos.

## 11. Limitações e pontos fracos

Em ordem de importância, com o que responder se alguém perguntar.

1. **A eficácia é estimativa nossa.** Nada nos dados diz se uma tratativa funciona. *Resposta:* o agente ganha nos seis cenários, e o próximo passo seria medir a eficácia real com o time.
2. **O ganho da IA sobre a regra depende de os problemas se repetirem.** *Resposta:* basta 1% de repetição, e o placar mostra também o caso em que ela perde.
3. **Os envios e as respostas são simulados.** O projeto mostra a decisão e o texto, não o efeito no cliente.
4. **O envio automático supõe que ninguém precisa conferir as respostas.** *Resposta:* é um teto, e o próximo passo seria medir esse tempo.
5. **O teto de R$ 20.000 por dia é alto.** Ele serve para limpar a fila acumulada, e sem conferência um erro da IA custa mais. *Resposta:* a tela mostra o resultado com R$ 5.000 e R$ 10.000, e o valor fica num arquivo que a operação pode mudar.
6. **Os 40% vêm de outro contexto.** A faixa é de atraso acima de 10 dias, e a aplicamos a avaria, extravio e outros.
7. **Só pela ordem, a lista do dia não é a que mais recupera.** Sem automação, os 150 da nossa lista recuperam R$ 6.364, e tratar os pedidos mais caros primeiro recuperaria R$ 6.431. *Resposta:* a lista troca um pouco de dinheiro por quem espera há mais tempo e por casos simples.
8. **A IA não aprende com o resultado.** Não há dado real do que aconteceu depois de cada ação.
9. **O agente cobra a transportadora pedido a pedido.** Uma cobrança só, com todos os pedidos parados, seria melhor.
10. **A confiança da IA é declarada por ela mesma.** Não é uma medida de acerto.
11. **A análise individual recebe alertas escritos à mão.** Ela não é tão independente quanto a política, que só vê o que a IA descobriu.
12. **O "hoje" é fixo em 30/09/2026.** A simulação anda 10 dias, mas não entram exceções novas.

## 12. Onde mexer

| Para mudar | Arquivo |
| --- | --- |
| Limites do que o agente faz sozinho | `backend/agente/docs/regras-do-agente.md`, na tabela Limites |
| Premissas e cenários | `backend/services/premissas.py` |
| Fórmulas e ações possíveis | `backend/services/risco.py` |
| Prazos, feriados e data de "hoje" | `backend/services/prazos.py` |
| Leitura e limpeza dos dados | `backend/repositories/armazenamento.py` e `backend/services/pedidos.py` |
| Investigação das causas | `backend/agente/padroes.py` e `backend/services/padroes.py` |
| Política: instruções, grupos e cuidados | `backend/agente/politica.py` e `backend/services/politica.py` |
| Placar da IA contra a regra | `backend/services/placar.py` |
| Análise de um pedido | `backend/agente/analise.py` e `backend/services/analises.py` |
| Travas | `backend/services/travas.py` |
| Fila do site e plano do dia | `backend/services/fila_da_ia.py`, `fila.py` e `plano.py` |
| Corrida até zerar | `backend/services/corrida.py` |
| Comparação dos limites de gasto | `backend/services/limites.py` |
| Acompanhamento e respostas simuladas | `backend/services/casos.py` e `backend/services/simulacao.py` |
| Conferência dos textos da IA | `backend/agente/validacao.py` e `backend/agente/fatos.py` |
| Modelos e provedores | `backend/agente/provedores.py` e `backend/agente/roteador.py` |
| Rodada diária | `backend/scripts/rodada.py` e `.github/workflows/rodada.yml` |
| Abas da tela | `frontend/src/abas/` |

Cada arquivo de instruções em `backend/agente/` tem uma `VERSAO`. Suba ao mudar as instruções: o que foi gravado com a anterior deixa de valer e precisa ser refeito antes de publicar.

Ao mudar uma premissa, os números das seções 4, 5, 7 e 8 deste documento ficam desatualizados. A tela se atualiza quando o backend reinicia.

## Glossário

| Termo | Significado |
| --- | --- |
| Exceção | Pedido que saiu do fluxo normal |
| Tratativa | O trabalho de resolver uma exceção |
| Valor em risco | Perda esperada se ninguém agir |
| Valor recuperável | Parte da perda que a ação evita, já sem o custo dela |
| Eficácia | Chance de a ação funcionar |
| Política | O que a IA decidiu para cada grupo de casos |
| Trava | Limite do código que manda um caso para uma pessoa |
| Cuidado | O que fazer diferente num reenvio para o erro não se repetir |
| Alarme falso | Pedido aberto como atraso, mas no prazo |
| CMV | Custo da mercadoria: 24% do valor |
| Margem | O que sobra da venda sem mercadoria e frete |
| Ticket médio | Valor médio dos pedidos de um cliente |
| Ruptura | Produto vendido sem haver estoque |
| SLA | Prazo contratado com a transportadora |
