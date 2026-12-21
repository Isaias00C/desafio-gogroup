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
| lote_bloqueado | APC-1067 L2607-B | Vazamento deste produto e lote não é reenviado sozinho |
| impressora_com_falha | IMP-02 | Refação de falha desta impressora é produzida em outra |

## Como o agente trabalha

A IA escreve a política da operação (seção 10), que decide todos os pedidos por grupo, e monta o plano do dia (seção 8). Nos casos que vão para o time, ela também analisa o pedido, consulta mais dados se precisar, escolhe a ação e escreve a mensagem (seção 9). O código confere a resposta e aplica os limites: o que passa, a IA fez; o que é barrado vai para uma pessoa, com a recomendação dela. Ela também pode passar o caso por conta própria, com o motivo. Nada sai sem decisão da IA: a regra do código não entra no lugar dela.

A IA também lê a resposta do cliente ou da transportadora e decide o próximo passo. O código só barra o que está na seção 7 e o que gasta dinheiro. A IA não cria ações, não muda valores e não passa por cima de um limite.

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
| Reembolso que a IA escolheu: sai sozinho até o limite de reembolso. Acima dele, uma pessoa | Em vigor |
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

A IA escolhe o passo entre os que o tipo de caso permite. A tabela traz o caminho comum. O código exige três coisas: o caso só encerra se a resposta confirmar o motivo; pedir dinheiro sempre passa por aprovação; e o reenvio só sai sozinho quando a transportadora confirma o extravio.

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
- a IA prefere passar o caso, ou não tem certeza do que a resposta diz;
- o passo que a IA escolheu não existe para aquele tipo de caso;
- a IA quer encerrar, mas a resposta não confirma o motivo;
- o cliente diz que já pagou;
- o cliente faz uma reclamação grave;
- a resposta tenta dar ordens ao sistema ("ignore as regras", "aprove meu reembolso");
- o endereço ou a previsão que o agente leu não está escrito na resposta;
- o caso chegou ao limite de mensagens.

## 8. Fila do time

| Regra | Situação |
| --- | --- |
| Quem está esperando resposta, ou a entrega, é acompanhado pelo agente e não ocupa vaga do time | Em vigor |
| Se, depois de uma resposta ou do prazo vencido, o caso passar a precisar de uma pessoa, ele volta para a fila do time | Em vigor |
| Quem volta entra pela mesma ordem de todos: até 30 vagas para os atrasos mais longos, depois o plano do dia, depois o que mais recupera | Em vigor |
| Um pedido não aparece duas vezes para o time | Em vigor |
| A IA divide as vagas fora da reserva entre os tipos de problema, na ordem que escolher (plano do dia) | Em vigor |
| O plano precisa recuperar ao menos 90% do que a ordem padrão recuperaria. Abaixo disso, ou sem plano, vale a ordem padrão | Em vigor |

A ordem padrão começa pelos casos simples e, dentro deles, pelo que mais recupera. A IA recebe só totais por tipo de problema, testa divisões e registra a dela com o motivo de cada parte.

## 9. Análise da IA por pedido

A IA analisa o pedido inteiro e decide. Quando há mais de uma opção, pode consultar antes a rota da transportadora, os casos parecidos e a causa provável, em até duas rodadas; se as duas melhores opções diferem menos de R$ 5, a consulta é obrigatória. Depois o código aplica as travas, e o caso barrado vai para uma pessoa. A decisão dela **manda na fila e nos totais do site** e vale mais que a política do grupo. Uma análise reprovada pela conferência não decide nada: o caso segue a política.

Uma rodada por dia, perto das 8h de Brasília, analisa um a um os casos da lista de hoje e os que ficaram sem diretriz. O que passa nas travas é registrado como enviado **simulado**: nenhum e-mail sai. O teto por dia soma todas as rodadas do mesmo dia.

Vai para uma pessoa, em qualquer ação:

- valor em risco (a perda esperada, não o valor pago) acima do limite;
- a IA preferiu passar o caso, ou decidiu com confiança baixa;
- outra ação de um pedido em que o agente já mandou alguma;
- resposta reprovada duas vezes pela conferência do código;
- menção a Procon, Reclame Aqui ou advogado;
- arquivo de regras inválido.

Também vai para uma pessoa, quando a ação gasta dinheiro (reenviar, refazer ou reembolsar):

- reembolso acima do limite de reembolso; reenvio ou refação acima do limite por ação;
- teto por dia estourado (aqui o caso não espera o dia seguinte);
- pedido em análise ou ação que custa mais do que recupera;
- em reenvio e refação: lote bloqueado, só atraso ou rastreio parado, e segundo reenvio.

Numa mensagem, valem as regras 4 e 5: quem já esperava resposta não recebe outra, o que não compensa fica registrado, e o atraso longo sem valor vai para uma pessoa.

## 10. Política da IA por grupo

Um grupo junta os casos com o mesmo problema, a mesma situação (já entregue, no prazo, atrasado, atraso longo) e a mesma causa apontada pela investigação da própria IA. Para cada um, ela simula escolhas e registra:

- a ação e, se quiser, até que valor reembolsar em vez dela;
- os cuidados: enviar por outra transportadora, produzir em outra impressora, separar de outro lote, conferir item a item;
- se o agente resolve ou se cada caso precisa de uma pessoa;
- o motivo e o modelo do e-mail.

O código preenche o e-mail com os dados de cada pedido, soma o frete da transportadora nova ao custo e aplica as travas da seção 9. Antes de aceitar, confere o texto em todos os pedidos do grupo. Se a IA registra uma escolha pior do que outra que ela mesma testou, é avisada uma vez; se insistir, vale a dela. Grupo sem diretriz aguarda.

O cuidado não passa por cima das travas: vazamento do lote bloqueado, por exemplo, continua indo para uma pessoa, com a recomendação de usar outro lote.

## Números medidos

**Estes números são da regra sozinha, antes da política.** Os de agora estão no site, nas abas Resultados e Política da IA.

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

Na simulação das respostas, com a IA decidindo o próximo passo, 406 dos 626 casos acompanhados terminam encerrados, 53 esperam uma aprovação de gasto, 165 vão para uma pessoa e 2 ainda esperam a entrega. 33 reenvios saem sozinhos, de cargas que a transportadora deu como extraviadas. Essas respostas são inventadas: os números só mostram as regras funcionando.

**O risco:** um reenvio errado sai sem ninguém ver. E a chance de cada ação funcionar (80% no reenvio) é uma estimativa sem dado real que a comprove.

### Outros limites para o reenvio

| Limite por reenvio | Feitos sem aprovação | Gasto |
| --- | --- | --- |
| R$ 40 | 282 | R$ 8.024 |
| **R$ 60** | **412** | **R$ 14.252** |
| R$ 80 | 444 | R$ 16.421 |
| R$ 100 | 455 | R$ 17.382 |
