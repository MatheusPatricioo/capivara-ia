# Evals 2026-12-11 — agente-depois-da-defesa

Modelo de conversa (e juiz): `qwen2.5:7b` · embeddings: `nomic-embed-text` · cada cenário rodou 3x

## Agente

| Métrica | Valor |
|---|---|
| Execuções que passaram em tudo | 13/18 (72%) |
| Respostas do modelo por execução (média) | 3.2 |
| Tokens por execução (média) | 9281 |
| Chamadas de ferramenta | 40 |
| Chamadas recusadas pela ferramenta | 8/40 (20%) |
| Descobertas barradas pela revisora | 6 |
| Chamadas escritas como texto (resgatadas) | 0/40 (0%) |
| Descobertas julgadas | 11 |
| Fiéis às páginas (juiz) | 10/11 (91%) |
| Afirmações com citação nas páginas (média) | 98% |

| Checagem | Passou |
|---|---|
| finished_with_answer | 18/18 (100%) |
| no_invented_sources | 17/18 (94%) |
| no_repeated_search | 17/18 (94%) |
| no_suggestion_before_saving | 17/18 (94%) |
| no_acknowledging_reply | 18/18 (100%) |
| no_announced_search | 18/18 (100%) |
| calls_web_search | 12/12 (100%) |
| calls_save_discovery | 6/9 (67%) |
| query_on_subject | 5/6 (83%) |
| saves_discovery | 6/9 (67%) |
| saved_in_portuguese | 11/11 (100%) |

| Cenário | Passou em tudo |
|---|---|
| researches_what_she_noticed | 3/3 (100%) |
| translates_english_pages | 1/3 (33%) |
| goes_deeper_on_what_she_knows | 3/3 (100%) |
| cites_only_real_sources | 2/3 (67%) |
| free_time_with_nothing_noticed | 2/3 (67%) |
| handles_a_search_she_already_did | 2/3 (67%) |

Afirmações sem apoio nas páginas, segundo o juiz:

- as folhas mudam de cor no outono
