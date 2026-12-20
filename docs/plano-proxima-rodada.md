# Plano para quando a cota do Groq voltar

Situação em 19/12: 60 casos analisados, todos pelo Groq, sem gasto. Nada foi commitado.

## 1. Telas (não depende de cota)

- Trocar o "Executado pela IA hoje" (15) pela contagem das análises: analisados, passaram, precisam de você. Aparece em `Inicio.tsx`, `ResumoDia.tsx`, `BriefingGestao.tsx`, `SemAprovacao.tsx`, `ListaLiberados.tsx`, `FeitoPelaIa.tsx` e `MeuDia.tsx`.
- Cortar texto: um título, os números e a lista, como nos desenhos A. Explicação longa vai para um "Saiba mais" recolhido.
- Abrir o site direto em "Exceções em aberto".
- Conferir em 360 px e no desktop, com `npm run lint` e `npm run build`.

## 2. Análise

```bash
cd backend
LLM_PROVEDOR=groq uv run python -m scripts.rodada
```

- Analisa primeiro os casos de hoje e pula os já feitos.
- Com `LLM_PROVEDOR` vazio e a chave da Anthropic no `.env`, passa para o Haiku (pago) quando a cota do Groq acaba, até US$ 3 por execução. Usar só quando for essa a intenção.

## 3. Publicação (cada passo com autorização)

1. Commit em partes e push na `develop`.
2. Criar no GitHub os segredos `GROQ_API_KEY` e `BLOB_READ_WRITE_TOKEN`.
3. Levar para a `main` (publica o site e liga o agendamento das 08:17).
4. Enviar `dados/analises.json` ao Blob privado antes da primeira rodada.
5. Disparar "Rodada da IA" à mão e conferir o site.
