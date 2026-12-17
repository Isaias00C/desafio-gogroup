# O que falta fazer

Data de referência dos dados: 30/09/2026.

## Já feito

- [x] Escolher o problema (Operações)
- [x] Separar os dados e o enunciado
- [x] Fazer uma primeira análise dos dados (resultados no fim desta página)
- [x] Criar a base: React + Vite (TypeScript) no front, FastAPI no back, Vercel para publicar
- [x] Criar o repositório Git local

## Decisões em aberto

- [x] **Dados no repositório público.** O desafio exige repositório público, mas proíbe compartilhar os dados e o enunciado. `dados/` e `docs/enunciado.md` ficam fora do Git, e a solução publicada lê os CSVs de um Vercel Blob privado.
- [ ] **O que a solução publicada mostra.** O link é aberto a qualquer pessoa. Definir quais campos de pedido e cliente aparecem na tela.
- [x] **Modelo de IA do agente.** Começar com o Groq (grátis), fácil de trocar depois. A chave fica no servidor, na variável `GROQ_API_KEY`, nunca no código, e com limite de uso, porque não há login.

## 1. Preparar os dados

- [ ] Remover as 42 linhas duplicadas e definir qual status vale em cada caso
- [ ] Recalcular a data prometida em dias úteis, com o feriado de 07/09
- [ ] Calcular os dias úteis de atraso de cada pedido
- [ ] Juntar pedidos, clientes e transportadoras numa base só

## 2. Calcular o dinheiro em risco e priorizar

- [ ] Definir a perda esperada por pedido: probabilidade de cancelamento, reembolso, reenvio (CMV + frete), contato de atendimento e queda na recompra
- [ ] Definir o valor de uma recompra. Os parâmetros dão a probabilidade, mas não o valor, então será uma premissa nossa e precisa ficar explícita
- [ ] Definir quanto cada tratativa consegue recuperar, por tipo de exceção. Também é premissa, porque os dados não trazem isso
- [ ] Montar a lista dos 150 pedidos do dia, com o motivo de cada um
- [ ] Comparar com a fila por ordem de chegada, em reais
- [ ] Testar se a conclusão se mantém quando as premissas mudam

## 3. Investigar as causas

- [ ] Confirmar os padrões listados abaixo e calcular o custo de cada um
- [ ] Separar o que é caso a caso do que é mudança de processo
- [ ] Sugerir uma ação e um responsável para cada causa de processo

## 4. Construir o agente de IA

- [ ] Definir a ação principal. Proposta: investigar o pedido, escolher a tratativa e deixar a mensagem pronta para o cliente ou para a transportadora
- [ ] Dar ao agente ferramentas para consultar pedido, cliente, transportadora e casos parecidos
- [ ] Manter os cálculos no código. O agente usa os números, não os inventa
- [ ] Definir o que ele faz sozinho e o que precisa de aprovação, como reembolso e reenvio
- [ ] Testar com casos de todos os 11 tipos de exceção, incluindo alarmes falsos de atraso
- [ ] Tratar falhas da API de IA sem derrubar a tela

## 5. Construir a tela

- [ ] Fila do dia, com prioridade, valor em risco e motivo
- [ ] Detalhe do pedido, com o agente trabalhando nele
- [ ] Painel de causas e de dinheiro em risco e recuperado

## 6. Publicar e entregar

- [ ] Conectar ao repositório público no GitHub, sem chaves nem dados indevidos
- [ ] Publicar e testar o link em janela anônima e no celular
- [ ] Atualizar o README com o link, os resultados e as premissas
- [ ] Enviar os dois links na página do desafio

---

## O que já descobrimos nos dados

Números calculados sobre os 2.000 pedidos únicos, que somam R$ 220.161 em valor pago.

### Problemas de qualidade

- **Duplicatas.** O arquivo tem 2.042 linhas para 2.000 pedidos. Em 42 pedidos a linha se repete, e só o status muda.
- **Data prometida errada.** O sistema soma o prazo em dias corridos, mas a regra do negócio usa dias úteis. Em 1.822 pedidos (91%), a data registrada é anterior à correta.
- **Alarmes falsos de atraso.** Pela data correta, 147 dos 497 pedidos abertos como `atraso_entrega` (30%) não estão atrasados: 75 foram entregues no prazo e 72 ainda estavam no prazo em 30/09.

### Causas prováveis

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
