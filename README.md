# Desafio AI-First Gogroup: Operações

Solução para o **Problema 2 (Operações)**: receber a fila de pedidos com exceção e ajudar o time a priorizar, investigar e resolver.

**Site, sem login:** https://desafio-gogroup-nine.vercel.app

Os envios são **simulados**: nenhum e-mail, reenvio ou reembolso sai de verdade.

## Resultado

A fila inteira, tratada por ordem de chegada ou pelo agente de IA mais o time. Medido em 21/12/2026:

| | Ordem de chegada | Agente de IA + time |
| --- | --- | --- |
| Dias para zerar a fila | 13 | 3 |
| Horas do time | 371 | 75 |
| Espera média de um caso | 5,7 dias | 0,2 dia |
| Atrasos longos tratados no primeiro dia, de 515 | 91 | 478 |
| Recuperado no primeiro dia | R$ 2.336 | R$ 23.719 |
| Recuperado no total | R$ 25.034 | R$ 26.644 |
| Perdido por causa da espera | R$ 1.610 | R$ 0 |
| Custo da IA na fila inteira | zero | US$ 0,98 |

- **A IA decidiu os 2.000 pedidos.** 1.624 não precisam de uma pessoa: 1.110 têm e-mail ou reembolso, 256 só ficam registrados, porque a mensagem custaria mais do que salva, 147 são alarmes falsos e 111 já esperavam resposta. Os outros 376 vão para o time, com a recomendação da IA.
- **O ganho é o tempo,** e quase todo ele vem de a IA resolver casos sem ocupar o time, não da ordem da fila. O total recuperado muda pouco, porque no fim os dois lados tratam a fila inteira.
- **Os 3 dias não contam os retornos.** Na simulação, 213 dos casos que o agente acompanha voltam depois para uma pessoa. Com eles, o time trata 589 casos (118 horas), e a fila zera no 4º dia, com mais 34 retornos nos dias seguintes.
- **Os valores em reais são estimativas,** com premissas nossas que aparecem na tela. A maior é a chance de cada ação funcionar.
- **Os números mudam um pouco quando a IA roda de novo.** Os de agora estão na aba Resultados.

### Quanto a IA pode gastar sozinha

É o que mais muda o resultado. As decisões da IA são as mesmas nas três linhas: muda só a soma de reenvios, refações e reembolsos que pode sair sem aprovação. O que não cabe espera o time.

| Limite por dia | A IA resolve | Vão para o time | Dias para zerar | Horas do time | Recuperado no primeiro dia |
| --- | --- | --- | --- | --- | --- |
| R$ 5.000 | 1.133 | 867 | 6 | 173 | R$ 13.522 |
| R$ 10.000 | 1.261 | 739 | 5 | 148 | R$ 16.261 |
| **R$ 20.000 (em uso)** | **1.624** | **376** | **3** | **75** | **R$ 23.719** |

Usamos R$ 20.000 porque há uma fila acumulada para limpar. O dinheiro das ações é o mesmo nos três casos: muda quem aprova. Em troca, um erro da IA custa mais. O limite fica num arquivo de texto que a operação pode mudar.

## Quem decide

A IA é o motor. Ela descobre as causas dos problemas, escreve a **política da operação** (para cada grupo de casos: o que fazer, com que cuidado para o erro não se repetir, quem trata e o e-mail) e analisa um a um os casos da lista de hoje. Em 21/12/2026, a política decidia 1.418 pedidos e a análise individual, 582. O código aplica a política pedido a pedido, faz as contas e barra o que passa dos limites de dinheiro. A regra escrita à mão só serve de comparação: um caso sem decisão da IA fica parado, não cai na regra.

| Se o mesmo problema se repete em | Só a regra | Regra com cuidados escritos à mão | Política da IA |
| --- | --- | --- | --- |
| 0% dos reenvios | R$ 28.227 | R$ 28.227 | R$ 27.994 |
| 10% | R$ 25.809 | R$ 26.739 | R$ 27.994 |
| 30% | R$ 20.974 | R$ 23.764 | R$ 27.994 |
| 50% | R$ 16.138 | R$ 20.788 | R$ 27.994 |

É o valor recuperado se a fila inteira fosse tratada de uma vez, sem a espera. **Os dados não dizem quanto um problema se repete:** a chance é premissa nossa, e por isso a tabela mostra várias. A conta supõe que o cuidado certo evita a repetição. A coluna do meio traz os cuidados que nós escrevemos à mão, e uma regra completada com os que a IA encontrou empataria com ela. O mérito da IA é achar esses cuidados sozinha, a partir da própria investigação. Se nada se repete, a política recupera um pouco menos que a regra.

**A tabela mede só a política.** Com as 582 análises individuais, que valem mais que ela, o total em vigor é R$ 26.644, ou R$ 1.350 a menos. A maior parte (R$ 1.141) vem de 65 vazamentos: a política manda reenviar de outro lote, mas a análise individual não recebe essa orientação e prefere reembolsar. É o próximo ponto a corrigir.

## O problema

Todos os dias, parte dos pedidos sai do fluxo normal: atrasa, extravia, falha na personalização, fica com pagamento pendente, entra em ruptura ou tem endereço divergente. Hoje o time trata essa fila por ordem de chegada.

São 2.000 pedidos na fila e capacidade para 150 tratativas por dia, ou seja, mais de 13 dias de trabalho só para o que já está aberto. A ordem em que se trata muda o resultado.

## O que a solução faz

1. **Investiga.** O agente cruza os dados (impressora, turno, transportadora, lote) e aponta as 5 maiores causas das exceções. O código confere as contagens e soma o valor em risco. À parte, o código mostra o erro no cálculo do prazo: 147 dos 497 atrasos abertos (30%) não são atrasos, porque o sistema conta dias corridos em vez de dias úteis.
2. **Decide.** A IA escreve a política de cada grupo de casos e analisa um a um os da lista de hoje.
3. **Executa.** O que passa nas travas sai com o e-mail escrito pela IA (envio simulado). Depois, ela lê as respostas, também simuladas, e escolhe o próximo passo.
4. **Organiza o dia do time.** Monta a lista dos 150 casos de hoje, com vagas reservadas para os atrasos longos e o plano do dia do agente. Uma pessoa aprova o que passa dos limites.
5. **Mostra o resultado.** Compara com a ordem de chegada em dinheiro, dias, horas do time e espera.

A tela tem dois perfis, que só mudam as abas:

| Perfil | Abas |
| --- | --- |
| Operador | Exceções em aberto e Exceções tratadas |
| Gestão | Briefing, Política da IA, Resultados, Decisões e Causas de exceção |

Nas listas, cada pedido aparece só com o código, a decisão e o e-mail. O caso aberto traz os dados do pedido, sem o código do cliente nem o total de compras dele.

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

Abra http://localhost:5173. A tela inicial mostra o resumo dos pedidos e os dois perfis.

O backend lê os arquivos do desafio na pasta `dados/`, na raiz do projeto. Para usar outra pasta, defina a variável de ambiente `DADOS_DIR`. Sem os arquivos, a tela avisa que os dados não foram encontrados.

No site publicado, os mesmos três CSVs e o que a IA gravou ficam num Vercel Blob privado, fora do repositório. O backend lê de lá quando existe `BLOB_STORE_ID` ou `BLOB_READ_WRITE_TOKEN`. Quem grava as decisões é a rodada diária; o site só marca no Blob quantas análises ao vivo já fez no dia.

Testes do backend: `uv run pytest`, dentro de `backend/`.

## Uso da API de IA

O agente usa o modelo `openai/gpt-oss-120b`, pelo [Groq](https://console.groq.com) (plano grátis), e, quando a cota do **dia** acaba e há chave da Anthropic, o `claude-haiku-5-5` (pago). As chamadas passam por uma camada única, com [LangChain](https://python.langchain.com) (`agente/provedores.py` e `agente/roteador.py`). O limite por minuto só espera: não troca de modelo. O gasto na Anthropic tem teto por execução (`ANTHROPIC_TETO_USD`, US$ 3). Cada resultado guarda o provedor, o modelo e os tokens.

Abrir a página não chama o modelo. No site, só o botão **Analisar este caso agora**, dentro de cada caso de "Exceções em aberto", chama: o agente analisa o caso na hora e a tela mostra cada passo. O resultado não muda a fila. Como o link é público, há limite de 20 análises por dia e 5 por visitante, e cada uma custa cerca de US$ 0,002. Para ligar o botão no site publicado, crie `ANTHROPIC_API_KEY` nas variáveis de ambiente do projeto no Vercel; sem ela, ele não aparece.

Fora isso, quem chama são a rodada diária e estes scripts, em `backend/`:

```
uv run python -m scripts.rodada                        # a rodada inteira: causas, política, plano, análises e envio simulado
uv run python -m scripts.investigar_padroes            # só as causas: o agente descobre as 5 maiores
uv run python -m scripts.escrever_politica             # só a política de cada grupo, a partir das causas
uv run python -m scripts.planejar_dia                  # só o plano: o agente divide as vagas do dia do time
uv run python -m scripts.analisar_pedidos --hoje --maximo 50  # só as análises, um pedido por vez
uv run python -m scripts.redigir_briefing              # redige o briefing a partir dos totais
uv run python -m scripts.gerar_leituras                # lê cada resposta simulada do catálogo, sem dado de pedido
uv run python -m scripts.testar_reembolso              # tenta enganar a IA com frases inventadas; só imprime
```

O produto é "IA primeiro": a IA decide todos os pedidos, pela política ou um a um, e o código barra o que vai para uma pessoa (valor em risco acima de R$ 150, reembolso acima de R$ 30, reenvio acima de R$ 60, teto de R$ 20.000 por dia, confiança baixa e outras, em [regras-do-agente.md](backend/agente/docs/regras-do-agente.md)). O que passa, a IA fez, com envio simulado; o que a IA ainda não decidiu aguarda e não sai sozinho. O `analisar_pedidos` grava `dados/analises.json`, que vale mais que a política na fila do site, e `dados/relatorio_analises.md`, para conferir o acerto à mão. Sem `--hoje`, analisa uma amostra variada em vez da lista de hoje. Com `--medir`, só estima o tamanho, sem chamar o modelo. Com `--refazer-reprovadas`, analisa de novo os casos em que a conferência recusou as respostas. Com `--provedor anthropic --rotulo haiku`, roda a mesma amostra no Claude, em arquivos separados, para comparar.

Cada um pula o que já foi feito e espera o limite por minuto. A priorização, os cálculos, as travas e o acompanhamento são código comum.

Para rodar os scripts, copie `backend/.env.example` para `backend/.env` e preencha `GROQ_API_KEY`. `ANTHROPIC_API_KEY` é opcional: sem ela, os scripts param quando a cota do Groq acaba. `LLM_PROVEDOR` força um dos dois. Sem chave nenhuma, a página funciona com o que já está guardado.

### Rodada diária

Perto das 8h de Brasília, o GitHub Actions ([rodada.yml](.github/workflows/rodada.yml)) roda `python -m scripts.rodada --blob`: a IA investiga as causas, escreve a política (se os dados mudaram), monta o plano do dia e analisa um a um os casos da lista de hoje; o código aplica as travas, registra o envio simulado do que passou e grava tudo no Vercel Blob, de onde o site publicado lê. Localmente, `uv run python -m scripts.rodada` faz o mesmo na pasta `dados/`.

Para funcionar no site publicado:

1. Nos segredos do repositório (Settings, Secrets and variables, Actions), crie `ANTHROPIC_API_KEY` (a rodada usa só o Claude Haiku, até US$ 3 por execução) e `BLOB_READ_WRITE_TOKEN` (o token do mesmo Blob onde estão os CSVs).
2. Deixe o código na `main`: o GitHub só agenda o que está no branch padrão.
3. Para aproveitar o que a IA já fez localmente, envie `politica.json`, `padroes.json`, `plano.json` e `analises.json`, da pasta `dados/`, ao Blob, com esses nomes, antes da primeira rodada. Sem a política, o site mostra os casos como "aguardando".
4. Espere o horário ou dispare em Actions, "Rodada da IA", "Run workflow". Ali dá para escolher quantos casos a IA analisa um a um (500, por exemplo): depois da lista de hoje, ela segue pelos que vão para o time e pelo resto da fila.

O GitHub pode atrasar o horário e desliga o agendamento de repositório público parado por 60 dias.

### Limites

| Limite | Valor | De quem |
| --- | --- | --- |
| Chamadas na investigação das causas | até 10 | da aplicação |
| Chamadas na política, por tipo de problema | até 6 | da aplicação |
| Chamadas por pedido analisado | até 4, contando consultas e correção | da aplicação |
| Chamadas por dia | 1.000 | da aplicação (o mesmo do plano grátis do Groq) |
| Tokens por minuto | 8.000 | do Groq, na conta do projeto |
| Tokens por dia | 200.000 | do Groq, na [tabela pública](https://console.groq.com/docs/rate-limits) |

Os limites do Groq foram consultados em 17/12/2026 e podem mudar.

### Consumo e custo

| O que a IA fez | Consumo |
| --- | --- |
| Política dos 2.000 pedidos, em 21/12/2026 | US$ 0,05 no Claude Haiku |
| Política mais as 582 análises individuais guardadas | US$ 0,98, com tudo ao preço do Haiku |
| Uma análise individual completa, com consultas | cerca de 9.000 tokens |
| As 20 leituras do catálogo de respostas, em 18/12/2026 | 19.598 tokens, uma vez só |

Por isso a fila inteira não passa caso a caso: a política decide todos, e a análise individual fica para a lista do dia.

| Modelo | US$ por milhão de tokens (entrada / saída) | Uso |
| --- | --- | --- |
| Groq, plano grátis | zero | vem primeiro nos scripts rodados na máquina, até a cota do dia |
| Claude Haiku 5.5 | 0,10 / 0,50 | faz a rodada diária e entra quando a cota do Groq acaba; escreveu a política atual |

Preços consultados em 17/12/2026, no [Groq](https://console.groq.com/docs/model/openai/gpt-oss-120b) e no [Claude](https://platform.claude.com/docs/en/about-claude/pricing).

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
| [docs/explicacao-do-projeto.md](docs/explicacao-do-projeto.md) | Como cada número é calculado, as premissas, os resultados e os pontos fracos |
| [backend/agente/docs/regras-do-agente.md](backend/agente/docs/regras-do-agente.md) | O que o agente faz sozinho e o que vai para uma pessoa. O código lê os limites daqui |
| [docs/api.md](docs/api.md) | O que cada rota da API devolve |
| [docs/agente-acompanhamento.md](docs/agente-acompanhamento.md) | Como o agente conduz um caso até fechar, com respostas simuladas |
| [docs/o-que-fazer.md](docs/o-que-fazer.md) | O que foi feito, o que ficou de fora e o que descobrimos nos dados |
| [docs/opspilot_ai_especificacao.md](docs/opspilot_ai_especificacao.md) | A visão de produto que serviu de referência. Não descreve o que está pronto |

A pasta `dados/` e o arquivo `docs/enunciado.md` existem só na máquina local, porque o desafio não permite compartilhar os dados nem o enunciado.
