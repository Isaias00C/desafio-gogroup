# O que foi feito e o que falta

Situação em 21/12/2026. Data de referência dos dados: 30/09/2026.

## Feito

- [x] **Dados.** 42 linhas repetidas removidas, data prometida refeita em dias úteis e pedidos, clientes e transportadoras juntos numa base só.
- [x] **Dinheiro em risco.** Perda esperada por pedido, valor recuperável por ação e premissas explícitas na tela.
- [x] **Causas.** O agente cruza os dados e aponta as 5 maiores, com ação e área responsável. O código confere as contas.
- [x] **Política.** A IA decide o que fazer em cada um dos 37 grupos de casos, com cuidados e e-mail. Cobre os 11 tipos de exceção e os alarmes falsos.
- [x] **Análise individual.** A IA olha um a um os casos da lista de hoje e pode consultar mais dados ou passar o caso para uma pessoa.
- [x] **Travas.** O código barra o que passa dos limites de dinheiro, a confiança baixa e o texto reprovado.
- [x] **Fila do time.** 150 casos por dia, com 30 vagas para os atrasos longos e o plano do dia do agente.
- [x] **Acompanhamento.** A IA lê as respostas (simuladas) e escolhe o próximo passo.
- [x] **Comparação.** Ordem de chegada contra agente mais time, dia a dia, e cenários com outras premissas.
- [x] **Rodada diária.** GitHub Actions, perto das 8h de Brasília.
- [x] **Sem depender do modelo na hora.** O site abre com o que já foi gravado: uma falha da API de IA não derruba a tela.
- [x] **Análise ao vivo.** Em cada caso em aberto, dá para ver o agente analisando na hora, com limite por dia. Precisa de `ANTHROPIC_API_KEY` no Vercel.

## Decisões tomadas

- **Dados fora do repositório.** O desafio exige repositório público e proíbe compartilhar os dados e o enunciado. `dados/` e `docs/enunciado.md` ficam fora do Git, e o site lê os CSVs de um Vercel Blob privado.
- **O que o site mostra.** O link é aberto a qualquer pessoa. As listas trazem só o código do pedido, a decisão e o e-mail. O caso aberto traz os dados do pedido, sem o código do cliente nem o total de compras dele.
- **Modelos.** Claude Haiku na rodada diária, com teto de US$ 3 por execução. Nos scripts rodados na máquina, Groq primeiro, por ser grátis, e Haiku quando a cota do dia acaba. Nenhuma chave fica no código, e o site não chama o modelo.

## Falta para a entrega

- [ ] Levar a `develop` para a `main`, que atualiza o site público
- [ ] Testar o link em janela anônima e no celular
- [ ] Enviar os dois links na página do desafio

## Ficou de fora

- Envio real de e-mails, reenvios e reembolsos.
- Aprender com o resultado das ações: não há dado real de resposta.
- Uma só cobrança para vários pedidos da mesma transportadora.
- Aprovação compartilhada: ela fica só no navegador de quem usa, porque não há login.
- Testes automáticos da tela.

---

## O que já descobrimos nos dados

Números calculados sobre os 2.000 pedidos únicos, que somam R$ 220.161 em valor pago.

### Problemas de qualidade

- **Duplicatas.** O arquivo tem 2.042 linhas para 2.000 pedidos. Em 42 pedidos a linha se repete, e só o status muda.
- **Data prometida errada.** O sistema soma o prazo em dias corridos, mas a regra do negócio usa dias úteis. Em 1.822 pedidos (91%), a data registrada é anterior à correta.
- **Alarmes falsos de atraso.** Pela data correta, 147 dos 497 pedidos abertos como `atraso_entrega` (30%) não estão atrasados: 75 foram entregues no prazo e 72 ainda estavam no prazo em 30/09.

### Causas prováveis

Nossa primeira análise, feita à mão. As causas que o site mostra são as que o agente encontrou, e podem variar.

| Exceção | Onde se concentra | Casos |
| --- | --- | --- |
| Atraso e rastreio parado | Rota Express em estados do Nordeste | 396 de 666 (59%) |
| Item faltante | CD2, turno da noite (157 desses 210 pedidos tinham brinde) | 210 de 278 (76%) |
| Avaria no transporte | Carga Norte | 98 de 186 (53%) |
| Falha de personalização | Impressora IMP-02 | 77 de 130 (59%) |
| Vazamento de produto | Produto APC-1067, lote L2607-B | 74 de 111 (67%) |
| Ruptura pós-venda | Marca Kokeshi | 59 de 121 (49%) |

A linha de atraso e rastreio parado ainda inclui os alarmes falsos. Contando só os atrasos reais, a Rota Express no Nordeste responde por 216 de 350 (62%).

### Cuidados

- O arquivo só traz pedidos com problema, sem o total de pedidos da operação. Dá para ver onde as exceções se concentram, mas não a taxa de falha de cada transportadora, máquina ou turno.
- 809 dos 2.000 pedidos já foram entregues. A perda possível e a tratativa são diferentes das de um pedido que ainda não chegou.
