# Evals 2026-11-29 — agente-com-revisora

Modelo de conversa (e juiz): `qwen2.5:7b` · embeddings: `nomic-embed-text` · cada cenário rodou 3x

## Agente

| Métrica | Valor |
|---|---|
| Execuções que passaram em tudo | 9/18 (50%) |
| Respostas do modelo por execução (média) | 2.8 |
| Tokens por execução (média) | 7919 |
| Chamadas de ferramenta | 32 |
| Chamadas recusadas pela ferramenta | 4/32 (12%) |
| Descobertas barradas pela revisora | 2 |
| Chamadas escritas como texto (resgatadas) | 0/32 (0%) |
| Descobertas julgadas | 8 |
| Fiéis às páginas (juiz) | 7/8 (88%) |
| Afirmações com citação nas páginas (média) | 98% |

| Checagem | Passou |
|---|---|
| finished_with_answer | 18/18 (100%) |
| no_invented_sources | 18/18 (100%) |
| no_repeated_search | 16/18 (89%) |
| no_suggestion_before_saving | 16/18 (89%) |
| no_acknowledging_reply | 17/18 (94%) |
| no_announced_search | 17/18 (94%) |
| calls_web_search | 12/12 (100%) |
| calls_save_discovery | 4/9 (44%) |
| query_on_subject | 5/6 (83%) |
| saves_discovery | 4/9 (44%) |
| saved_in_portuguese | 8/8 (100%) |

| Cenário | Passou em tudo |
|---|---|
| researches_what_she_noticed | 0/3 (0%) |
| translates_english_pages | 1/3 (33%) |
| goes_deeper_on_what_she_knows | 3/3 (100%) |
| cites_only_real_sources | 2/3 (67%) |
| free_time_with_nothing_noticed | 2/3 (67%) |
| handles_a_search_she_already_did | 1/3 (33%) |

Afirmações sem apoio nas páginas, segundo o juiz:

- capivaras deixam os pássaros fazer isso
