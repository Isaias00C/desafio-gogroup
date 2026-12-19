# Desafio AI-First Gogroup: Operações

Solução para o **Problema 2 (Operações)**: receber a fila de pedidos com exceção e ajudar o time a priorizar, investigar e resolver.

**Situação:** a página, a API, o agente de IA e o envio automático (simulado) funcionam na máquina local. Falta publicar.

## O problema

Todos os dias, parte dos pedidos sai do fluxo normal: atrasa, extravia, falha na personalização, fica com pagamento pendente, entra em ruptura ou tem endereço divergente. Hoje o time trata essa fila por ordem de chegada.

São 2.000 pedidos na fila e capacidade para 150 tratativas por dia, ou seja, mais de 13 dias de trabalho só para o que já está aberto. A ordem em que se trata muda o resultado.

## O que vamos fazer

Proposta inicial, em quatro partes:

1. **Priorizar.** Calcular o dinheiro em risco de cada pedido (cancelamento, reenvio, reembolso e perda de recompra) e montar a lista dos 150 que devem ser tratados hoje, com o motivo de cada um.
2. **Investigar.** Mostrar as causas por trás das exceções e separar o que se resolve caso a caso do que exige mudar o processo.
3. **Resolver com um agente de IA.** O agente trabalha sozinho, fora da página: investiga os pedidos que pedem aprovação, lê as respostas (simuladas) que chegam aos casos em acompanhamento e redige o briefing. Uma pessoa aprova o que envolve dinheiro. O site mostra totais e, por pedido, só o código e o que foi decidido.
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

No site publicado, os mesmos três CSVs ficam num Vercel Blob privado, fora do repositório. O backend lê de lá quando existe `BLOB_STORE_ID` ou `BLOB_READ_WRITE_TOKEN`. As investigações da IA são lidas de lá, em `investigacoes.json`; o site não grava no Blob, então é preciso enviar o arquivo depois de rodar o script.

Testes do backend: `uv run pytest`, dentro de `backend/`.

## Uso da API de IA

O agente usa o modelo `openai/gpt-oss-120b`, pelo [Groq](https://console.groq.com). O site não chama o modelo: abrir ou usar a página não gasta nada. Quem chama são três scripts, em `backend/`:

```
uv run python -m scripts.gerar_leituras             # lê cada resposta simulada do catálogo, sem dado de pedido
uv run python -m scripts.redigir_briefing           # redige o briefing a partir dos totais
uv run python -m scripts.investigar_lote --maximo 10   # investiga os pedidos de hoje que pedem aprovação
```

Cada um pula o que já foi feito e espera o limite por minuto. A priorização, os cálculos, o envio automático e o acompanhamento são código comum.

Para rodar os scripts, copie `backend/.env.example` para `backend/.env` e preencha `GROQ_API_KEY`. Sem a chave, a página funciona com o que já está guardado.

### Limites

| Limite | Valor | De quem |
| --- | --- | --- |
| Chamadas por investigação | até 6 | da aplicação |
| Chamadas por dia | 100 | do Groq, na conta do projeto |
| Tokens por minuto | 8.000 | do Groq, na conta do projeto |
| Tokens por dia | 200.000 | do Groq, na [tabela pública](https://console.groq.com/docs/rate-limits) |

Os limites do Groq foram consultados em 17/12/2026 e podem mudar.

### Consumo

Investigações: medido em 5 investigações reais, em 17/12/2026. É uma amostra pequena.

| | Chamadas | Tokens de entrada | Tokens de saída | Total |
| --- | --- | --- | --- | --- |
| Uma investigação (média) | 2,2 | 3.900 | 1.100 | 5.000 (de 4.200 a 7.400) |
| 25 investigações | 55 | 98.000 | 28.000 | 126.000 |

Pela média, os limites do Groq comportam cerca de 39 investigações por dia. As 20 leituras do catálogo, em 18/12/2026, gastaram 20 chamadas e 19.598 tokens, uma vez só.

### Custo

| Opção | US$ por milhão de tokens (entrada / saída) | 25 investigações | 30 dias, 25 por dia |
| --- | --- | --- | --- |
| Groq, sem pagar (**em uso**) | zero | zero | zero |
| Groq pago | 0,33 / 0,71 | US$ 0,05 | US$ 1,57 |
| Claude Haiku 5.5 | 0,10 / 0,50 | US$ 0,02 | US$ 0,71 |
| Claude Sonnet 5.5 | 2,00 / 10,00 | US$ 0,48 | US$ 14,30 |

- **Os valores do Claude são estimativa,** com os tokens medidos no Groq. Cada modelo conta tokens de um jeito: com 30% a mais, o Haiku vai a US$ 0,03 nas 25 investigações. A qualidade das respostas do Claude não foi testada.
- **A API do Claude não tem plano grátis.** Usar o Claude exigiria também reescrever `backend/agente/cliente_groq.py`.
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
