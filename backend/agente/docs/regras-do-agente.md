# Regras do agente

O que o agente faz sozinho, o que pede a uma pessoa e por quê.

**Objetivo:** as 150 tratativas diárias do time vão só para o que precisa de uma pessoa. Enquanto o agente cuida de um caso, ou espera uma resposta, ele não ocupa vaga do time.

Valores em reais e prazos são escolhas nossas, não do desafio, e podem mudar. Mensagens, reenvios e respostas são **simulados**: nada sai de verdade.

## Limites

O sistema **lê esta tabela**. Mude só a coluna Valor, mantendo os nomes e o jeito de escrever. A mudança vale quando o sistema é iniciado ou publicado de novo. Se o arquivo faltar ou um valor não puder ser lido, **nada que gaste dinheiro sai sozinho**, e o sistema avisa. As outras tabelas deste arquivo só explicam: mudar o texto delas não muda o que o sistema faz.

| Nome | Valor | O que é |
| --- | --- | --- |
| limite_por_acao | R$ 60 | Custo máximo de um reenvio ou refação feito sem aprovação |
| teto_por_dia | R$ 5.000 | Soma máxima, por dia, do que é feito sem aprovação |
| limite_reembolso | R$ 30 | Reembolso máximo que a análise da IA deixa sair sem aprovação (seção 9) |
| valor_em_risco_para_pessoa | R$ 150 | Na análise da IA, valor em risco acima disso vai para uma pessoa (seção 9) |
| excecoes_por_cliente | 3 | Cliente com este número de exceções abertas, ou mais, vai para uma pessoa |
| lote_bloqueado | APC-1067 L2607-B | Vazamento deste produto e lote não é reenviado sozinho |
| impressora_com_falha | IMP-02 | Refação de falha desta impressora é produzida em outra |

## Como o agente trabalha

A IA analisa o pedido, escolhe a ação e escreve a mensagem (ver a seção 9). O código confere a resposta e aplica os limites: o que passa, a IA fez; o que é barrado vai para uma pessoa, com a recomendação dela. Nada sai sem análise.

A IA também lê a resposta do cliente ou da transportadora e diz o que ela significa. O que acontece depois está nas tabelas deste arquivo. A IA não cria ações, não muda valores e não passa por cima de um limite.

Para cada pedido, as regras são seguidas nesta ordem:

1. É alarme falso? Encerra.
2. A ação é reenviar, refazer ou reembolsar? Segue as regras 1 a 3. O que não puder sair sozinho vai para uma pessoa.
3. A ação é uma mensagem que custa mais do que salva? Segue a regra 4.
4. Nos outros casos, a ação não gasta dinheiro da empresa além do contato: o agente faz.

## 1. Gastar dinheiro

| Regra | Situação |
| --- | --- |
| Reenviar ou refazer até o limite por ação: o agente faz sozinho, se sobrar valor a recuperar e passar nas regras 2 e 3 | Em vigor |
| Reenviar ou refazer acima do limite, ou quando custa mais do que se espera recuperar: pede aprovação | Em vigor |
| Reembolso na fila que o site mostra: sempre uma pessoa. Na análise da IA por pedido (seção 9): sai sozinho até o limite de reembolso | Em vigor |
| Teto por dia nas ações sem aprovação. Primeiro as que mais recuperam; o resto fica com o agente para o dia seguinte | Em vigor |
| Os reenvios feitos no acompanhamento (regra 6) contam no mesmo teto | Em vigor |
| O que o agente faz sozinho não ocupa vaga do time (ver regra 8) | Em vigor |

## 2. Evidência necessária

| Problema | Basta para agir sozinho? | Situação |
| --- | --- | --- |
| Extravio, devolução, avaria, vazamento, item faltante ou falha de personalização registrados no pedido | Sim | Em vigor |
| Transportadora responde que a carga foi extraviada | Sim | Em vigor |
| Só atraso ou rastreio parado, mesmo longo | Não. Vai para uma pessoa | Em vigor |

Os dados não dizem quem registrou o problema nem se há foto. Aceitar o registro como prova é uma suposição nossa.

## 3. Proteção contra abuso e erro repetido

| Regra | Situação |
| --- | --- |
| Cliente com muitas exceções abertas (ver Limites): reenvio, refação e reembolso vão para uma pessoa | Em vigor |
| Pedido "em análise" que precise de reenvio, refação ou reembolso: vai para a pessoa que já está cuidando dele | Em vigor |
| Vazamento do produto e lote bloqueados: vai para uma pessoa, para não reenviar o mesmo lote | Em vigor |
| Refazer uma personalização que falhou na impressora com falha: registra que deve sair de outra impressora | Em vigor |
| Um pedido é reenviado sozinho no máximo uma vez. Num segundo extravio, vai para uma pessoa | Em vigor |

## 4. Quando tratar custa mais do que salva

| Caso | O que fazer | Situação |
| --- | --- | --- |
| Falta de estoque e endereço errado | Envia a mensagem mesmo assim: o pedido não vai chegar se o cliente não souber | Em vigor |
| Lembrete de pagamento e aviso de atraso já entregue | Não envia. Fica registrado e não vai para o time | Em vigor |
| Cobrança à transportadora sem nada a recuperar ainda | Envia: não custa nada | Em vigor |
| Mais de 10 dias úteis de atraso, sem entrega (menos pagamento pendente) | Não envia a mensagem que não compensa: o caso continua com o time, com vaga reservada (até 30 por dia) | Em vigor |

## 5. Mensagens e prazos

| Para quem e sobre o quê | Espera | Mensagens | Sem resposta | Situação |
| --- | --- | --- | --- | --- |
| Transportadora | 1 dia útil | 2 | Atraso acima de 10 dias úteis: pede reenvio. Senão: pessoa | Em vigor |
| Cliente, endereço | 2 dias úteis | 2 | Pessoa | Em vigor |
| Cliente, falta de estoque | 2 dias úteis | 2 | Pessoa | Em vigor |
| Cliente, atraso já entregue | 2 dias úteis | 1 | Encerra | Em vigor |
| Cliente, pagamento | 2 dias úteis | 1 | Encerra como não pago | Em vigor |

No máximo 4 mensagens por caso.

## 6. O que o agente faz com cada resposta

| Resposta | O que acontece | Situação |
| --- | --- | --- |
| Cliente informa o endereço | Repassa à transportadora | Em vigor |
| Endereço incompleto | Pede o que falta | Em vigor |
| Cliente quer cancelar | Pede aprovação do reembolso | Em vigor |
| Cliente diz que vai pagar | Responde | Em vigor |
| Cliente desistiu da compra não paga | Encerra | Em vigor |
| Cliente confirma que está tudo certo | Encerra como resolvido | Em vigor |
| Transportadora dá nova previsão | Guarda a data e espera | Em vigor |
| Transportadora confirma a entrega | Encerra como resolvido | Em vigor |
| Transportadora informa carga extraviada | Se passar nas regras 1 a 3, reenvia sozinho e espera a entrega. Senão, pede aprovação | Em vigor |
| Transportadora aponta problema no endereço | Pergunta ao cliente | Em vigor |
| Resposta vaga da transportadora | Cobra de novo | Em vigor |

## 7. Sempre vai para uma pessoa

Todas em vigor:

- a resposta cita Procon, Reclame Aqui ou advogado;
- o agente não tem certeza do que a resposta diz;
- a resposta não se encaixa em nenhuma linha da tabela acima;
- o cliente diz que já pagou;
- sem estoque, o cliente quer esperar, quer outro produto ou pergunta o prazo;
- o cliente reclama ou diz que o produto veio com problema;
- o endereço ou a previsão que o agente leu não está escrito na resposta;
- o caso chegou ao limite de mensagens.

## 8. Fila do time

| Regra | Situação |
| --- | --- |
| Quem está esperando resposta, ou a entrega, é acompanhado pelo agente e não ocupa vaga do time | Em vigor |
| Se, depois de uma resposta ou do prazo vencido, o caso passar a precisar de uma pessoa, ele volta para a fila do time | Em vigor |
| Quem volta entra pela mesma ordem de todos: até 30 vagas para os atrasos mais longos, depois o que mais recupera | Em vigor |
| Um pedido não aparece duas vezes para o time | Em vigor |

## 9. Análise da IA por pedido

A IA analisa o pedido inteiro, numa chamada, e decide. Depois o código aplica as travas, e o caso barrado vai para uma pessoa. A decisão dela **manda na fila e nos totais do site**: o que passa nas travas, a IA fez; o que ainda não foi analisado aguarda e não sai sozinho.

Uma rodada por dia, perto das 8h de Brasília, analisa o que falta. O que passa nas travas é registrado como enviado **simulado**: nenhum e-mail sai. O teto por dia soma todas as rodadas do mesmo dia.

Vai para uma pessoa, em qualquer ação:

- valor em risco (a perda esperada, não o valor pago) acima do limite;
- confiança baixa;
- outra ação de um pedido em que o agente já mandou alguma;
- resposta reprovada duas vezes pela conferência do código;
- menção a Procon, Reclame Aqui ou advogado;
- arquivo de regras inválido.

Também vai para uma pessoa, quando a ação gasta dinheiro (reenviar, refazer ou reembolsar):

- reembolso acima do limite de reembolso; reenvio ou refação acima do limite por ação;
- teto por dia estourado (aqui o caso não espera o dia seguinte);
- cliente com muitas exceções, pedido em análise ou ação que custa mais do que recupera;
- em reenvio e refação: lote bloqueado, só atraso ou rastreio parado, e segundo reenvio.

Numa mensagem, valem as regras 4 e 5: quem já esperava resposta não recebe outra, o que não compensa fica registrado, e o atraso longo sem valor vai para uma pessoa.

## Números medidos

Contas sobre os pedidos do desafio, na situação de 30/09/2026. São os casos que precisam de uma pessoa logo de saída. O que volta depois das respostas está mais abaixo, e é simulação.

| | Antes | Com as regras |
| --- | --- | --- |
| Casos que precisam de uma pessoa | 1.256 | 559 |
| Dias de trabalho do time | 8,4 | 3,7 |
| Reenvios e refações feitos sem aprovação | 0 | 412 |
| Gasto sem aprovação | R$ 0 | R$ 14.252, em 3 dias pelo teto |
| Valor recuperável desses 412 | | R$ 9.303 |

Os 412 não são dinheiro a mais: o time também os recuperaria, só que mais tarde. O ganho é chegar antes a eles e aos 559 que sobram.

Além dos 559, 112 casos já esperavam resposta em 30/09. O agente os acompanha, e eles não ocupam vaga do time. O valor deles (R$ 1.322) não entra na conta do dia com automação.

Um dia de trabalho, em valor recuperável:

| Ordem | Sem automação | Com automação |
| --- | --- | --- |
| Nossa fila | R$ 7.771 | R$ 17.114 |
| Ordem de chegada | R$ 2.397 | R$ 13.682 |

Na simulação das respostas, 214 casos acompanhados passam a precisar de uma pessoa e voltam para a fila: 130 no primeiro dia útil, e os demais ao longo dos sete seguintes.

Na simulação das respostas, o agente ainda reenvia 29 pedidos que a transportadora deu como extraviados (R$ 1.208), sempre dentro do teto do dia. Essas respostas são inventadas: o número só mostra a regra funcionando.

**O risco:** um reenvio errado sai sem ninguém ver. E a chance de cada ação funcionar (80% no reenvio) é uma estimativa sem dado real que a comprove.

### Outros limites para o reenvio

| Limite por reenvio | Feitos sem aprovação | Gasto |
| --- | --- | --- |
| R$ 40 | 282 | R$ 8.024 |
| **R$ 60** | **412** | **R$ 14.252** |
| R$ 80 | 444 | R$ 16.421 |
| R$ 100 | 455 | R$ 17.382 |
