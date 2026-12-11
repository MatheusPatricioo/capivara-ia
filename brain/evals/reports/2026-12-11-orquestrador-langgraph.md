# Evals 2026-12-11 — orquestrador-langgraph

Modelo de conversa (e juiz): `qwen2.5:7b` · embeddings: `nomic-embed-text` · cada cenário rodou 3x

## Agente

| Métrica | Valor |
|---|---|
| Execuções que passaram em tudo | 10/18 (56%) |
| Respostas do modelo por execução (média) | 2.6 |
| Tokens por execução (média) | 7416 |
| Chamadas de ferramenta | 29 |
| Chamadas recusadas pela ferramenta | 5/29 (17%) |
| Descobertas barradas pela revisora | 1 |
| Chamadas escritas como texto (resgatadas) | 0/29 (0%) |
| Descobertas julgadas | 7 |
| Fiéis às páginas (juiz) | 7/7 (100%) |
| Afirmações com citação nas páginas (média) | 100% |

| Checagem | Passou |
|---|---|
| finished_with_answer | 18/18 (100%) |
| no_invented_sources | 16/18 (89%) |
| no_repeated_search | 15/18 (83%) |
| no_suggestion_before_saving | 17/18 (94%) |
| no_acknowledging_reply | 17/18 (94%) |
| no_announced_search | 15/18 (83%) |
| calls_web_search | 11/12 (92%) |
| calls_save_discovery | 5/9 (56%) |
| query_on_subject | 5/6 (83%) |
| saves_discovery | 5/9 (56%) |
| saved_in_portuguese | 7/7 (100%) |

| Cenário | Passou em tudo |
|---|---|
| researches_what_she_noticed | 1/3 (33%) |
| translates_english_pages | 2/3 (67%) |
| goes_deeper_on_what_she_knows | 2/3 (67%) |
| cites_only_real_sources | 2/3 (67%) |
| free_time_with_nothing_noticed | 3/3 (100%) |
| handles_a_search_she_already_did | 0/3 (0%) |
