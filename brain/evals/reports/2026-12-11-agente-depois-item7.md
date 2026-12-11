# Evals 2026-12-11 — agente-depois-item7

Modelo de conversa (e juiz): `qwen2.5:7b` · embeddings: `nomic-embed-text` · cada cenário rodou 3x

## Agente

| Métrica | Valor |
|---|---|
| Execuções que passaram em tudo | 12/18 (67%) |
| Respostas do modelo por execução (média) | 3.0 |
| Tokens por execução (média) | 8902 |
| Chamadas de ferramenta | 36 |
| Chamadas recusadas pela ferramenta | 6/36 (17%) |
| Descobertas barradas pela revisora | 5 |
| Chamadas escritas como texto (resgatadas) | 0/36 (0%) |
| Descobertas julgadas | 9 |
| Fiéis às páginas (juiz) | 7/9 (78%) |
| Afirmações com citação nas páginas (média) | 95% |

| Checagem | Passou |
|---|---|
| finished_with_answer | 18/18 (100%) |
| no_invented_sources | 18/18 (100%) |
| no_repeated_search | 17/18 (94%) |
| no_suggestion_before_saving | 18/18 (100%) |
| no_acknowledging_reply | 17/18 (94%) |
| no_announced_search | 17/18 (94%) |
| calls_web_search | 12/12 (100%) |
| calls_save_discovery | 6/9 (67%) |
| query_on_subject | 6/6 (100%) |
| saves_discovery | 6/9 (67%) |
| saved_in_portuguese | 8/8 (100%) |

| Cenário | Passou em tudo |
|---|---|
| researches_what_she_noticed | 3/3 (100%) |
| translates_english_pages | 1/3 (33%) |
| goes_deeper_on_what_she_knows | 2/3 (67%) |
| cites_only_real_sources | 2/3 (67%) |
| free_time_with_nothing_noticed | 2/3 (67%) |
| handles_a_search_she_already_did | 2/3 (67%) |

Afirmações sem apoio nas páginas, segundo o juiz:

- As folhas mudam de cor no outono
- light pollution makes it harder for fireflies to see each other's signals
