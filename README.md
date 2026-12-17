# Desafio AI-First Gogroup: Operações

Solução para o **Problema 2 (Operações)**: receber a fila de pedidos com exceção e ajudar o time a priorizar, investigar e resolver.

**Situação:** primeira versão da página e da API funcionando na máquina local, com decisões tomadas por regras. Falta construir o agente de IA e publicar.

## O problema

Todos os dias, parte dos pedidos sai do fluxo normal: atrasa, extravia, falha na personalização, fica com pagamento pendente, entra em ruptura ou tem endereço divergente. Hoje o time trata essa fila por ordem de chegada.

São 2.000 pedidos na fila e capacidade para 150 tratativas por dia, ou seja, mais de 13 dias de trabalho só para o que já está aberto. A ordem em que se trata muda o resultado.

## O que vamos fazer

Proposta inicial, em quatro partes:

1. **Priorizar.** Calcular o dinheiro em risco de cada pedido (cancelamento, reenvio, reembolso e perda de recompra) e montar a lista dos 150 que devem ser tratados hoje, com o motivo de cada um.
2. **Investigar.** Mostrar as causas por trás das exceções e separar o que se resolve caso a caso do que exige mudar o processo.
3. **Resolver com um agente de IA.** Para cada pedido, o agente consulta os dados, decide a ação recomendada e deixa a tratativa pronta, como a mensagem ao cliente ou a cobrança à transportadora. Uma pessoa aprova o que envolve dinheiro.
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

No site publicado, os mesmos três CSVs ficam num Vercel Blob privado, fora do repositório. O backend lê de lá quando existe `BLOB_STORE_ID` ou `BLOB_READ_WRITE_TOKEN`. As investigações da IA e a contagem do limite diário também ficam lá, em `investigacoes.json`.

Testes do backend: `uv run pytest`, dentro de `backend/`.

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
