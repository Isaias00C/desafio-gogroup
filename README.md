# Desafio AI-First Gogroup: Operações

Solução para o **Problema 2 (Operações)**: receber a fila de pedidos com exceção e ajudar o time a priorizar, investigar e resolver.

**Situação:** funciona na máquina local: página, API, política da IA, análises e envio automático (simulado). O site publicado ainda roda uma versão anterior.

## Quem decide

A IA é o motor. Ela descobre as causas dos problemas, escreve a **política da operação** (para cada grupo de casos: o que fazer, com que cuidado para o erro não se repetir, quem trata e o e-mail) e analisa um a um os casos que vão para o time. O código aplica a política pedido a pedido, faz as contas e barra o que passa dos limites de dinheiro. A regra escrita à mão só serve de comparação: um caso sem decisão da IA fica parado, não cai na regra.

| Se o mesmo problema se repete em | Só a regra | Regra com cuidados escritos à mão | Política da IA |
| --- | --- | --- | --- |
| 0% dos reenvios | R$ 28.227 | R$ 28.227 | R$ 27.994 |
| 10% | R$ 25.809 | R$ 26.739 | R$ 27.994 |
| 30% | R$ 20.974 | R$ 23.764 | R$ 27.994 |
| 50% | R$ 16.138 | R$ 20.788 | R$ 27.994 |

É o valor recuperado se a fila inteira fosse tratada de uma vez, sem a espera. **Os dados não dizem quanto um problema se repete:** a chance é premissa nossa, e por isso a tabela mostra várias. A conta supõe que o cuidado certo evita a repetição. A coluna do meio traz os cuidados que nós escrevemos à mão, e uma regra completada com os que a IA encontrou empataria com ela. O mérito da IA é achar esses cuidados sozinha, a partir da própria investigação. Se nada se repete, a política recupera um pouco menos que a regra.

## O problema

Todos os dias, parte dos pedidos sai do fluxo normal: atrasa, extravia, falha na personalização, fica com pagamento pendente, entra em ruptura ou tem endereço divergente. Hoje o time trata essa fila por ordem de chegada.

São 2.000 pedidos na fila e capacidade para 150 tratativas por dia, ou seja, mais de 13 dias de trabalho só para o que já está aberto. A ordem em que se trata muda o resultado.

## O que vamos fazer

Proposta inicial, em quatro partes:

1. **Priorizar.** Calcular o dinheiro em risco de cada pedido (cancelamento, reenvio, reembolso e perda de recompra) e montar a lista dos 150 que devem ser tratados hoje, com o motivo de cada um. O agente de IA classifica o esforço de cada caso, e os simples vêm antes.
2. **Investigar.** Mostrar as 5 maiores causas das exceções. O agente cruza os dados (impressora, turno, transportadora, lote), vê o valor em risco de cada grupo e aponta as causas; o código confere as contagens e soma o valor em risco.
3. **Resolver com um agente de IA.** O agente trabalha sozinho, fora da página: escreve e manda os e-mails do que as regras liberam (mensagens, reenvios e refações, com envio simulado) ou passa o caso para uma pessoa, e aí ele volta para a fila do time, investiga os pedidos que pedem aprovação, lê as respostas (simuladas) que chegam aos casos em acompanhamento e redige o briefing. Uma pessoa aprova o que passa dos limites. O site mostra totais e, por pedido, só o código e o que foi decidido.
4. **Provar com números.** Comparar a nossa fila com a ordem de chegada e mostrar quanto dinheiro a mais é recuperado.

## O que entregar

- Link público da solução funcionando, sem login e sem senha.
- Repositório público no GitHub com o código.

## Como rodar

Precisa de Node.js e [uv](https://docs.astral.sh/uv/). Use dois terminais.

Backend:

```
cd backend
uv run uvicorn main:app --reload
```

Frontend:

```
cd frontend
npm install
npm run dev
```

Abra http://localhost:5173. A parte superior deve mostrar o resumo dos pedidos.

O backend lê os arquivos do desafio na pasta `dados/`, na raiz do projeto. Para usar outra pasta, defina a variável de ambiente `DADOS_DIR`. Sem os arquivos, a tela avisa que os dados não foram encontrados.

No site publicado, os mesmos três CSVs ficam num Vercel Blob privado, fora do repositório. O backend lê de lá quando existe `BLOB_STORE_ID` ou `BLOB_READ_WRITE_TOKEN`. As investigações da IA são lidas de lá, em `investigacoes.json`; o site não grava no Blob, então é preciso enviar o arquivo depois de rodar o script. A exceção é a rodada diária da IA, que grava as próprias análises lá.

Testes do backend: `uv run pytest`, dentro de `backend/`.

## Uso da API de IA

O agente usa o modelo `openai/gpt-oss-120b`, pelo [Groq](https://console.groq.com) (plano grátis), e, quando a cota do **dia** acaba e há chave da Anthropic, o `claude-haiku-5-5` (pago). As chamadas passam por uma camada única, com [LangChain](https://python.langchain.com) (`agente/provedores.py` e `agente/roteador.py`). O limite por minuto só espera: não troca de modelo. O gasto na Anthropic tem teto por execução (`ANTHROPIC_TETO_USD`, US$ 3). Cada resultado guarda o provedor, o modelo e os tokens.

O site não chama o modelo: abrir ou usar a página não gasta nada. Quem chama são a rodada diária e estes scripts, em `backend/`:

```
uv run python -m scripts.gerar_leituras             # lê cada resposta simulada do catálogo, sem dado de pedido
uv run python -m scripts.testar_reembolso           # tenta enganar a IA com frases inventadas; só imprime
uv run python -m scripts.redigir_briefing           # redige o briefing a partir dos totais
uv run python -m scripts.investigar_lote --maximo 10   # investiga os pedidos de hoje que pedem aprovação
uv run python -m scripts.investigar_padroes            # o agente descobre as 5 maiores causas das exceções
uv run python -m scripts.escrever_politica             # a IA escreve a política de cada grupo, a partir das causas
uv run python -m scripts.planejar_dia                  # o agente divide as vagas do dia do time (o analisar_pedidos também faz)
uv run python -m scripts.analisar_pedidos --maximo 50  # a IA analisa uma amostra e o código aplica as travas
```

O produto é "IA primeiro": a IA decide todos os pedidos, pela política ou um a um, e o código barra o que vai para uma pessoa (valor em risco acima de R$ 150, reembolso acima de R$ 30, reenvio acima de R$ 60, teto de R$ 5.000 por dia, confiança baixa e outras, em [regras-do-agente.md](backend/agente/docs/regras-do-agente.md)). O que passa, a IA fez, com envio simulado; o que a IA ainda não decidiu aguarda e não sai sozinho. O `analisar_pedidos` grava `dados/analises.json`, que manda na fila do site, e `dados/relatorio_analises.md`, para conferir o acerto à mão. Com `--hoje`, analisa a lista de hoje em vez da amostra. Com `--medir`, só estima o tamanho, sem chamar o modelo. Com `--refazer-reprovadas`, analisa de novo os casos em que a conferência recusou as respostas. Com `--provedor anthropic --rotulo haiku`, roda a mesma amostra no Claude, em arquivos separados, para comparar.

Cada um pula o que já foi feito e espera o limite por minuto. A priorização, os cálculos, as travas e o acompanhamento são código comum.

Para rodar os scripts, copie `backend/.env.example` para `backend/.env` e preencha `GROQ_API_KEY`. `ANTHROPIC_API_KEY` é opcional: sem ela, os scripts param quando a cota do Groq acaba. `LLM_PROVEDOR` força um dos dois. Sem chave nenhuma, a página funciona com o que já está guardado.

### Rodada diária

Perto das 8h de Brasília, o GitHub Actions ([rodada.yml](.github/workflows/rodada.yml)) roda `python -m scripts.rodada --blob`: a IA investiga as causas, escreve a política (se os dados mudaram), monta o plano do dia e analisa um a um os casos da lista de hoje, até a cota; o código aplica as travas, registra o envio simulado do que passou e grava tudo no Vercel Blob, de onde o site publicado lê. Localmente, `uv run python -m scripts.rodada` faz o mesmo na pasta `dados/`.

Para funcionar no site publicado:

1. Nos segredos do repositório (Settings, Secrets and variables, Actions), crie `GROQ_API_KEY`, `ANTHROPIC_API_KEY` (opcional: assume quando a cota do Groq acaba, até US$ 3 por execução) e `BLOB_READ_WRITE_TOKEN` (o token do mesmo Blob onde estão os CSVs).
2. Leve o código para a `main`: o GitHub só agenda o que está no branch padrão.
3. Para aproveitar análises feitas localmente, envie `politica.json`, `padroes.json`, `plano.json` e `analises.json`, da pasta `dados/`, ao Blob, com esses nomes, antes da primeira rodada. Sem a política, o site mostra os casos como "aguardando".
4. Dispare a primeira em Actions, "Rodada da IA", "Run workflow".

A cota do Groq é da conta: rodar os scripts na máquina com a mesma chave gasta a da rodada. O GitHub pode atrasar o horário e desliga o agendamento de repositório público parado por 60 dias.

### Limites

| Limite | Valor | De quem |
| --- | --- | --- |
| Chamadas por investigação | até 6 | da aplicação |
| Chamadas por caso executado | 1, ou 2 se o texto for recusado | da aplicação |
| Chamadas por dia | 1.000 | da aplicação (o mesmo do plano grátis do Groq) |
| Tokens por minuto | 8.000 | do Groq, na conta do projeto |
| Tokens por dia | 200.000 | do Groq, na [tabela pública](https://console.groq.com/docs/rate-limits) |

Os limites do Groq foram consultados em 17/12/2026 e podem mudar.

### Consumo

Investigações: medido em 5 investigações reais, em 17/12/2026. É uma amostra pequena.

| | Chamadas | Tokens de entrada | Tokens de saída | Total |
| --- | --- | --- | --- | --- |
| Uma investigação (média) | 2,2 | 3.900 | 1.100 | 5.000 (de 4.200 a 7.400) |
| 25 investigações | 55 | 98.000 | 28.000 | 126.000 |

Pela média, os limites do Groq comportam cerca de 39 investigações por dia. As 20 leituras do catálogo, em 18/12/2026, gastaram 20 chamadas e 19.598 tokens, uma vez só. A execução de 20 casos, em 19/12/2026, gastou 20 chamadas e 17.362 tokens. Uma análise individual completa, com consultas, gasta cerca de 9.000 tokens. Por isso a fila inteira não passa caso a caso: a política dos 2.000 pedidos, em 21/12/2026, custou US$ 0,05 no Haiku.

### Custo

| Opção | US$ por milhão de tokens (entrada / saída) | 25 investigações | 30 dias, 25 por dia |
| --- | --- | --- | --- |
| Groq, sem pagar (**em uso**) | zero | zero | zero |
| Groq pago | 0,33 / 0,71 | US$ 0,05 | US$ 1,57 |
| Claude Haiku 5.5 | 0,10 / 0,50 | US$ 0,02 | US$ 0,71 |
| Claude Sonnet 5.5 | 2,00 / 10,00 | US$ 0,48 | US$ 14,30 |

- **Os valores do Claude são estimativa,** com os tokens medidos no Groq. Cada modelo conta tokens de um jeito: com 30% a mais, o Haiku vai a US$ 0,03 nas 25 investigações. A qualidade das respostas do Claude não foi testada.
- **A API do Claude não tem plano grátis.** Por isso o Groq vem primeiro, e o Claude só entra quando a cota do dia acaba.
- **Preços consultados em 17/12/2026:** [Groq](https://console.groq.com/docs/model/openai/gpt-oss-120b) e [Claude](https://platform.claude.com/docs/en/about-claude/pricing).

## Verificações automáticas

A cada push na `develop` ou na `main`, o GitHub Actions ([ci.yml](.github/workflows/ci.yml)) roda os testes do backend, o lint e o build do frontend, e procura chaves e dados do desafio nos arquivos.

Para fazer essa última verificação também antes de cada commit, rode uma vez na raiz do projeto:

```
git config core.hooksPath .githooks
```

O Vercel publica a `main` no link público e a `develop` num link de teste.

## Pastas

| Caminho | Conteúdo |
| --- | --- |
| [frontend/](frontend/) | Tela em React + Vite (TypeScript) |
| [backend/](backend/) | API em FastAPI |
| [vercel.json](vercel.json) | Publica o front e o back no mesmo projeto do Vercel |
| [docs/api.md](docs/api.md) | O que cada rota da API devolve |
| [docs/o-que-fazer.md](docs/o-que-fazer.md) | O que falta fazer, decisões em aberto e o que já descobrimos nos dados |

A pasta `dados/` e o arquivo `docs/enunciado.md` existem só na máquina local, porque o desafio não permite compartilhar os dados nem o enunciado.
