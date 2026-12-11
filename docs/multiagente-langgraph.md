# Multiagente em LangGraph

O mesmo fluxo de [Multiagente](multiagente.md) (pesquisadora, revisora de fontes e artista) refeito como grafo em LangGraph. Ele convive com o fluxo nativo: `MULTI_AGENT_ORCHESTRATOR` no `brain/.env` escolhe qual roda, e o eval de agente aceita `--orquestrador native|langgraph`.

Os papéis, prompts, ferramentas e checagens são os mesmos. Muda só **quem decide o próximo passo**: no nativo, laços e `if` em Python; no LangGraph, as arestas do grafo.

<p align="center">
      <img src="media/capivarinha-multiagente.gif" alt="Multiagente: pesquisadora, revisora e artista" width="720">
</p>

## Os dois grafos

**O turno da pesquisadora** (`GraphConversation`): ela pensa, as ferramentas rodam, e o grafo volta para ela até que responda sem chamar ferramenta ou acabem os passos (`MAX_TOOL_STEPS`).

```mermaid
flowchart LR
    S((início)) --> R[pesquisadora]
    R -->|chamou ferramenta| T[ferramentas]
    T -->|ainda tem passos| R
    T -->|passos acabaram| F((fim: erro de limite))
    R -->|respondeu| E((fim))
```

**Salvar uma descoberta** (`GraphSaveDiscoveryTool`): a entrega dela é conferida, a revisora julga, e só uma descoberta aprovada é salva e desenhada.

```mermaid
flowchart LR
    S((início)) --> P[preparar<br/>campos e fontes]
    P --> R{revisora}
    R -->|aprovada| SV[salvar] --> A[artista] --> E((fim))
    R -->|barrada| X((fim: o recado volta para ela))
```

Cada nó chama o passo que o fluxo nativo já tem (`_before_step`, `_run_tool`, `_discovery_from`, `_review`, `_store`, `_sketch`). Por isso as mensagens de erro, o rastreamento no Langfuse e as regras são as mesmas nos dois. O código está em `brain/src/application/langgraph_flow.py`, e os testes em `test_graph_conversation.py` e `test_graph_save_discovery_tool.py` repetem, para o grafo, os casos do fluxo nativo.

## Medido pelos evals

Eval de agente, `qwen2.5:7b` local, 6 cenários, cada um 3 vezes (18 execuções), com a revisora ligada, no mesmo dia e na mesma máquina ([nativo](../brain/evals/reports/2026-12-11-orquestrador-native.md) · [LangGraph](../brain/evals/reports/2026-12-11-orquestrador-langgraph.md)):

| Medida | Nativo | LangGraph |
|---|---|---|
| Execuções que passaram em tudo | 11/18 (61%) | 10/18 (56%) |
| Terminaram com resposta | 18/18 | 18/18 |
| Respostas do modelo por execução | 2,7 | 2,6 |
| Tokens por execução | 7.633 | 7.416 |
| Chamadas de ferramenta | 31 | 29 |
| Chamadas recusadas pela ferramenta | 3 (10%) | 5 (17%) |
| Descobertas salvas | 9 | 7 |
| Descobertas barradas pela revisora | 1 | 1 |
| Fiéis às páginas (juiz) | 7/9 (78%) | 7/7 (100%) |
| Afirmações com citação nas páginas | 93% | 100% |
| Tempo total do eval (com o juiz) | 259 s | 213 s |

**Como ler:** os dois rodam o mesmo código de decisão, e a diferença entre as colunas vem do modelo, que responde com temperatura 0,8 e não repete as mesmas escolhas de uma execução para outra. Para ter uma ideia desse ruído: o fluxo nativo passou em tudo em 50% das execuções em 29/11 ([relatório](../brain/evals/reports/2026-11-29-agente-com-revisora.md)) e em 61% agora, sem mudança no fluxo. Com 18 execuções, diferenças desse tamanho não mostram que um orquestrador é melhor que o outro.

As duas recusas a mais do LangGraph em `no_invented_sources` são o nó de preparar funcionando: ela citou uma página que não tinha buscado, a ferramenta recusou e nada foi salvo com fonte inventada. O tempo também acompanha o que o modelo fez (menos chamadas, menos descobertas para o juiz ler), não o orquestrador: o grafo em si não chama o modelo.

## Qual usar

O padrão continua `native`. Os evals não mostram ganho de qualidade nem de custo com o LangGraph, e o fluxo nativo tem uma dependência a menos.

O LangGraph passa a valer a pena quando o fluxo crescer em direções que ele já resolve: pausar para um humano aprovar uma descoberta (interrupções), retomar um turno de onde parou (checkpoints) ou rodar papéis em paralelo. Com o fluxo de hoje, curto e fixo, as duas versões fazem a mesma coisa.

## Versão fixada

`langgraph==1.3.1` e `langgraph-sdk<0.4.16` no `pyproject.toml`. A partir do `langgraph-sdk` 0.4.16 (puxado pelo `langgraph` 1.3.2), o SDK passa a depender do `meteorjson`, uma DLL sem assinatura que o Controle de Aplicativo Inteligente do Windows bloqueia, e o `import` falha. As versões anteriores usam o `orjson`, que carrega normalmente.
