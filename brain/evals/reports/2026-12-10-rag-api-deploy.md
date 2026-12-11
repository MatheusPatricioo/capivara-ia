# Evals 2026-12-10 — rag-api-deploy

Modelo de conversa (e juiz): `qwen2.5:7b` · embeddings: `nomic-embed-text` · cada cenário rodou 3x

## Recuperação (RAG)
30 perguntas: 24 com resposta na memória, 6 sem resposta. Cada linha liga mais um passo do pipeline.

| Variante | recall@1 | recall@3 | MRR | Decisões certas | Lembrou errada | Não lembrou | Regra de decisão |
|---|---|---|---|---|---|---|---|
| 1. Vetor do texto inteiro (como era) | 0.71 | 0.79 | 0.76 | 57% | 13 | 0 | limite 0.50 |
| 2. + prefixos de tarefa | 0.62 | 0.88 | 0.76 | 57% | 7 | 6 | limite 0.65 |
| 3. + chunks e busca híbrida (RRF) | 0.88 | 0.96 | 0.93 | 77% | 5 | 2 | limite 0.60 |
| 4. + reescrita da pergunta | 0.92 | 0.96 | 0.95 | 80% | 5 | 1 | limite 0.60 |
| 5. + rerank com LLM | 0.92 | 0.96 | 0.95 | 97% | 0 | 1 | rerank com LLM |
| 6. Híbrida + rerank, sem reescrita | 0.88 | 0.96 | 0.93 | 97% | 0 | 1 | rerank com LLM |

Decisões erradas da melhor variante (5. + rerank com LLM):

- "um passarinho fazendo casinha de lama no poste": esperada `joao-de-barro`, veio nada
