# Evals 2026-12-11 — orquestrador-native

Modelo de conversa (e juiz): `qwen2.5:7b` · embeddings: `nomic-embed-text` · cada cenário rodou 3x

## Agente

| Métrica | Valor |
|---|---|
| Execuções que passaram em tudo | 11/18 (61%) |
| Respostas do modelo por execução (média) | 2.7 |
| Tokens por execução (média) | 7633 |
| Chamadas de ferramenta | 31 |
| Chamadas recusadas pela ferramenta | 3/31 (10%) |
| Descobertas barradas pela revisora | 1 |
| Chamadas escritas como texto (resgatadas) | 0/31 (0%) |
| Descobertas julgadas | 9 |
| Fiéis às páginas (juiz) | 7/9 (78%) |
| Afirmações com citação nas páginas (média) | 93% |

| Checagem | Passou |
|---|---|
| finished_with_answer | 18/18 (100%) |
| no_invented_sources | 18/18 (100%) |
| no_repeated_search | 17/18 (94%) |
| no_suggestion_before_saving | 17/18 (94%) |
| no_acknowledging_reply | 17/18 (94%) |
| no_announced_search | 17/18 (94%) |
| calls_web_search | 11/12 (92%) |
| calls_save_discovery | 7/9 (78%) |
| query_on_subject | 4/6 (67%) |
| saves_discovery | 7/9 (78%) |
| saved_in_portuguese | 9/9 (100%) |

| Cenário | Passou em tudo |
|---|---|
| researches_what_she_noticed | 1/3 (33%) |
| translates_english_pages | 2/3 (67%) |
| goes_deeper_on_what_she_knows | 2/3 (67%) |
| cites_only_real_sources | 2/3 (67%) |
| free_time_with_nothing_noticed | 3/3 (100%) |
| handles_a_search_she_already_did | 1/3 (33%) |

Afirmações sem apoio nas páginas, segundo o juiz:

- As folhas mudam de cor no outono
- light pollution makes it harder for fireflies to see each other's signals
