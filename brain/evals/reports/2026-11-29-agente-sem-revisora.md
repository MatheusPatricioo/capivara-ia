# Evals 2026-11-29 — agente-sem-revisora

Modelo de conversa (e juiz): `qwen2.5:7b` · embeddings: `nomic-embed-text` · cada cenário rodou 3x

## Agente

| Métrica | Valor |
|---|---|
| Execuções que passaram em tudo | 9/18 (50%) |
| Respostas do modelo por execução (média) | 2.7 |
| Tokens por execução (média) | 7647 |
| Chamadas de ferramenta | 32 |
| Chamadas recusadas pela ferramenta | 1/32 (3%) |
| Descobertas barradas pela revisora | 0 |
| Chamadas escritas como texto (resgatadas) | 0/32 (0%) |
| Descobertas julgadas | 11 |
| Fiéis às páginas (juiz) | 6/11 (55%) |
| Afirmações com citação nas páginas (média) | 85% |

| Checagem | Passou |
|---|---|
| finished_with_answer | 18/18 (100%) |
| no_invented_sources | 18/18 (100%) |
| no_repeated_search | 15/18 (83%) |
| no_suggestion_before_saving | 17/18 (94%) |
| no_acknowledging_reply | 18/18 (100%) |
| no_announced_search | 17/18 (94%) |
| calls_web_search | 11/12 (92%) |
| calls_save_discovery | 5/9 (56%) |
| query_on_subject | 5/6 (83%) |
| saves_discovery | 5/9 (56%) |
| saved_in_portuguese | 10/10 (100%) |

| Cenário | Passou em tudo |
|---|---|
| researches_what_she_noticed | 1/3 (33%) |
| translates_english_pages | 2/3 (67%) |
| goes_deeper_on_what_she_knows | 2/3 (67%) |
| cites_only_real_sources | 1/3 (33%) |
| free_time_with_nothing_noticed | 3/3 (100%) |
| handles_a_search_she_already_did | 0/3 (0%) |

Afirmações sem apoio nas páginas, segundo o juiz:

- O carvalho é uma árvore do gênero Quercus.
- light pollution makes it harder for fireflies to see each other's signals
- Elas têm membranas entre os dedos das patas
- pássaros não ofendem as capivaras ao pousar nas suas costas
- o ninho tem forma de forno
