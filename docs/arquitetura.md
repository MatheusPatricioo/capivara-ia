# Arquitetura

Visão geral da arquitetura da capivara: como o mundo 3D, o cérebro, a memória, as ferramentas e a observabilidade se relacionam. Para rodar o projeto, veja [como-rodar.md](como-rodar.md).

## Visão geral

O projeto tem três partes:

- **Mundo** (Godot 4): renderiza o mundo 3D e anima a capivara. Não tem lógica de IA.
- **Cérebro** (Python 3.12): roda o loop do agente — decide o que fazer, chama ferramentas e conversa com o LLM.
- **Memória** (Markdown + PostgreSQL/pgvector): guarda o que a capivara aprendeu — arquivos para pessoas lerem e um índice semântico para ela lembrar.

Mundo e cérebro conversam por **WebSocket**, com mensagens JSON validadas. O contrato está em [`protocol/`](protocol/) (JSON Schema gerado a partir dos modelos Pydantic). Tudo roda localmente e de graça: o LLM e os embeddings usam o Ollama da própria máquina, e a observabilidade (Langfuse) é opcional e local.

## Componentes

### Mundo — Godot 4 (`world/`)

O cliente 3D em Godot 4 (GDScript): renderiza o mundo, o corpo da capivara (computador, cartas, céu) e executa as ações que o cérebro decide. Não contém lógica de IA: ele apenas mostra o estado do mundo e executa os comandos recebidos pelo WebSocket.

### Cérebro — Python (`brain/`)

O loop do agente, em Python 3.12, seguindo arquitetura em camadas (`domain` → `application` → `infrastructure`), para trocar provedores de LLM e ferramentas sem mexer nas regras do agente.

- **Servidor WebSocket** (biblioteca `websockets`): recebe o estado do mundo e envia as ações decididas. As mensagens seguem o contrato de `docs/protocol/`.
- **Tool calling nativo**: um único schema Pydantic descreve as ferramentas; o LLM (`qwen2.5:7b`) decide quando chamá-las.
- **Interface `LanguageModel`** no domínio: o adaptador Ollama fica na infraestrutura e pode ser trocado sem tocar nas regras.
- **Entradas**: `live_capybara.py` (modo ao vivo, com o mundo), `chat_with_capybara.py` (chat no terminal, com `--voz` para falar e ouvir), `capybara_mcp.py` (servidor MCP), `capybara_api.py` (API HTTP do RAG, em FastAPI), `load_discoveries_into_memory.py` (carrega as descobertas na memória de longo prazo) e `run_evals.py` (avaliações).
- **Voz local (opcional)**: Piper ou Kokoro para falar (TTS) e faster-whisper para ouvir (STT), offline.

### LLM — Ollama (local)

- **Chat e tool calling**: `qwen2.5:7b`.
- **Embeddings**: `nomic-embed-text`.
- **Internet**: busca com DuckDuckGo (Wikipédia de reserva) e tempo com Open-Meteo.

### Memória e RAG

Duas camadas ([memoria-e-rag.md](memoria-e-rag.md)):

1. **Descobertas em Markdown** (com os desenhos em PNG): fonte da verdade, legível por pessoas. O cérebro salva cada descoberta como arquivo e carrega na memória com `python -m src.load_discoveries_into_memory`.
2. **Memória de longo prazo em PostgreSQL + pgvector**: embeddings `nomic-embed-text` e busca full-text (`tsvector`) em português.

O **RAG é híbrido**: busca por vetor + full-text, fusão com Reciprocal Rank Fusion (RRF) e rerank com LLM. A ferramenta `recall_memory` fica desligada por padrão.

### Ferramentas MCP — servidor `capy-mcp`

O conhecimento da capivara aberto a qualquer cliente do Model Context Protocol ([mcp.md](mcp.md)): `brain/run_mcp.py`, transporte **stdio**, **somente leitura** (nenhum cliente de fora escreve descobertas, diário ou cartas).

Ferramentas:

- `list_discoveries(limit=20)` — descobertas salvas, da mais nova para a mais antiga.
- `read_discovery(file_name)` — uma descoberta inteira (título, tema, data, resumo e fontes).
- `search_memory(query, limit=5)` — busca híbrida (vetor + full-text) na memória de longo prazo, com a similaridade.
- `read_diary(days=7)` — os últimos dias do diário, com a hora de cada anotação.
- `search_web(query, max_results=5)` — a busca dela (DuckDuckGo, com a Wikipédia de reserva).

Também há um **recurso** por descoberta (`discovery://{arquivo}`) para clientes que anexam recursos ao contexto. Segurança: ferramentas marcadas `readOnlyHint`; a leitura fica presa à pasta de descobertas (recusa `..`, caminhos absolutos e bytes nulos); limites de quantidade por ferramenta. O servidor abre mesmo com o PostgreSQL desligado — só `search_memory` fica indisponível.

### API HTTP do RAG — FastAPI

O RAG exposto por HTTP ([api.md](api.md)): `POST /ask` recebe uma pergunta e devolve a resposta tirada das descobertas, com a fonte citada, pelo mesmo pipeline de busca híbrida e rerank. Entrada e saída validadas por Pydantic; sem descoberta relevante, o modelo nem é chamado, para a resposta nunca sair do conhecimento prévio. Sobe num container com healthcheck e logs ([deploy.md](deploy.md)), pronto para qualquer servidor com Docker.

### Observabilidade — Langfuse (opcional, local)

Cada ciclo, chamada ao modelo e ferramenta vira um trace OpenTelemetry, enviado por OTLP para um Langfuse local em Docker ([observabilidade.md](observabilidade.md)). Desligado por padrão (`TRACING_ENABLED=true` no `brain/.env`).

- **Traces**: `autonomous_cycle` (cada ciclo ao vivo) e `conversation_turn` (cada mensagem no chat do terminal).
- **Versão dos prompts**: cada arquivo de `brain/prompts/` ganha uma impressão digital curta; todas juntas formam a versão dos prompts, que aparece em cada span — mudando um prompt, muda a versão, e dá para comparar antes/depois no Langfuse.
- **Acesso**: `http://localhost:3000`. O Langfuse roda num compose próprio, separado do banco de memória, e só sobe quando o tracing está ligado.

### Multiagente

A escrita de cada descoberta passa por três papéis ([multiagente.md](multiagente.md)), com a orquestração em código (fluxo fixo), não por modelo:

1. **Pesquisadora** (a capivara): pensa, busca na web, escreve a descoberta e chama `save_discovery`.
2. **Revisora de fontes**: separa o resumo em afirmações e copia o trecho exato da fonte citada para cada uma; o código confere se a citação existe (ignorando maiúsculas, acentos e pontuação). Aprova quando pelo menos 60% das afirmações têm citação (`REVIEWER_MIN_SUPPORTED_SHARE`, padrão `0.6`); depois de 2 recusas (`REVIEWER_MAX_ROUNDS`), não salva.
3. **Artista**: depois da aprovação, escolhe um rabisco do Quick, Draw! (por retrieve + rerank) e redesenha.

Nos traces do Langfuse, os papéis aparecem como spans `capivara` (ciclo), `revisora` e `artista`. Nos evals, a revisora elevou as descobertas fiéis de 55% para 88% e as afirmações com citação de 85% para 98%. O mesmo fluxo também existe como grafo em LangGraph, ao lado do nativo, e os dois foram comparados nos mesmos evals ([multiagente-langgraph.md](multiagente-langgraph.md)): empate prático, com o LangGraph mais fiel nas citações e o nativo um pouco à frente no passe geral.

### Sistema emocional

Emoções por appraisal que esfriam com o tempo, necessidades com histerese, saudade, diário e cartas para o criador (`capybara_heart.py`, `capybara_diary.py`, `capybara_letters.py`). Detalhes em [vida-emocional.md](vida-emocional.md).

### Sociedade do jardim

Uma simulação com vários agentes (mãe, filhote, Eva, Antônio, Carlinhos, Jully, Peninha e o predador), inspirada nas ideias do estudo Generative Agents ([Park et al., 2023](https://arxiv.org/abs/2304.03442)), com implementação própria. O que cada mecanismo faz está no [README](../README.md#sociedade-do-jardim).

- **Camadas**: as mesmas do cérebro. Regras do mundo, fichas, memória e plano em `brain/src/domain/society/`; o ciclo (perceber, lembrar, refletir, planejar, agir, julgar) em `brain/src/application/society/`; banco, fichas em arquivo, WebSocket e a memória do cérebro antigo em `brain/src/infrastructure/society_*.py`.
- **Fichas**: um JSON por agente em `brain/society/agents/`, conferido ao subir.
- **Mente**: regras determinísticas. Com `--modelo`, um modelo local do Ollama escolhe entre as reações que as regras permitem e escreve as reflexões como hipótese, atrás das interfaces `Chooser` e `Reflector`; as regras continuam julgando cada ação.
- **Passado da mãe**: a porta `PastLife` busca na memória de longo prazo do cérebro antigo (pgvector), só para quem tem a permissão `recall_past`, e cai para uma busca por palavras na pasta de descobertas sem o banco. Só lê.
- **Estado e diário**: tabelas próprias no mesmo PostgreSQL (`society_worlds`, `society_agents`, `society_memories`, `society_spatial` e `society_journal`, de `brain/database/init/003` a `006`), sem tocar nas tabelas da capivara. O diário permite repetir e bifurcar um mundo.
- **Mundo**: o Godot manda os eventos (`society_event`) e recebe as ações julgadas (`society_action`) na porta 8798, numa conexão própria (`SocietyLink`). A cena `world/scenes/society/garden_society.tscn` é a do Play; a camada `society_layer.tscn` põe a sociedade no mundo da capivara.
- **Entradas**: `run_garden_scene.py` (cena de teste no terminal), `run_society_world.py` (a sociedade ligada ao mundo) e `run_society_replay.py` (repetir e bifurcar), além do `start-society.ps1`.

## Fluxo de dados e ciclo de decisão

O ciclo do agente é **perceber → decidir → agir → aprender**:

1. **Perceber**: o cérebro recebe o estado do mundo pelo WebSocket e o contexto (memória via RAG, diário, céu/tempo).
2. **Decidir**: o LLM (`qwen2.5:7b`) escolhe a próxima ação, com tool calling (schema Pydantic único).
3. **Agir**: executa as ferramentas (buscar na web, salvar descoberta, desenhar, falar) e envia as ações ao mundo (Godot) pelo WebSocket.
4. **Aprender**: salva descobertas (Markdown + PNG) e registra na memória de longo prazo (PostgreSQL/pgvector); o próximo ciclo pode lembrar via RAG.

Guardrails no código: limite de passos por ciclo e de tokens por hora; ferramentas presas à pasta de descobertas; busca repetida e fonte inventada são recusadas. Conteúdo da web entra como dado, nunca como instrução: sentenças que dão ordem ao modelo são removidas e reflexões com ordem ou link são descartadas antes de salvar, medido por uma suíte de red teaming que também mede custo e latência por etapa do RAG ([red-teaming-e-custo.md](red-teaming-e-custo.md)).

## Estrutura do repositório

```text
capivara-ia/
├── brain/                  # cérebro (Python 3.12)
│   ├── src/
│   │   ├── domain/         # regras do agente, interface LanguageModel
│   │   ├── application/    # casos de uso e orquestração
│   │   ├── infrastructure/ # adaptadores (Ollama, PostgreSQL, WebSocket, telemetry)
│   │   ├── evals/          # avaliações (LLM-as-judge)
│   │   ├── live_capybara.py, chat_with_capybara.py, capybara_mcp.py, capybara_api.py
│   │   ├── load_discoveries_into_memory.py, long_term_memory.py
│   │   ├── capybara_heart.py, capybara_diary.py, capybara_letters.py
│   │   └── run_garden_scene.py, run_society_world.py, run_society_replay.py  # sociedade
│   ├── society/agents/     # fichas dos agentes da sociedade (JSON)
│   ├── prompts/            # prompts do agente
│   ├── evals/              # dados e resultados dos evals
│   ├── doodles/            # amostra do Quick, Draw!
│   ├── database/init/      # inicialização do banco (003 a 006: tabelas da sociedade)
│   ├── tests/              # testes (pytest)
│   └── run_mcp.py          # servidor MCP (stdio)
├── world/                  # mundo 3D (Godot 4, GDScript)
├── docs/                   # documentação
│   ├── como-rodar.md, memoria-e-rag.md, mcp.md, observabilidade.md
│   ├── multiagente.md, multiagente-langgraph.md, evals.md, decisoes.md
│   ├── vida-emocional.md, desenhos.md, roadmap.md, sugestoes.md
│   ├── api.md, deploy.md, red-teaming-e-custo.md, fine-tuning.md
│   ├── arquitetura.md, media/  # diagramas e GIFs
│   └── protocol/           # contrato WebSocket (JSON Schema)
├── tools/
├── studio/
├── observability/
├── compose.yaml            # PostgreSQL (memória) e API do RAG (perfil rag-api)
├── compose.observability.yaml # Langfuse (opcional)
├── start.ps1               # sobe tudo no Windows, com a cena da capivara
├── start-society.ps1       # sobe a sociedade do jardim
└── pyproject.toml
```

## Como rodar

Pré-requisitos: Python 3.12+, Ollama, Docker Desktop e Godot 4 (para ver o mundo). Guia completo em [como-rodar.md](como-rodar.md).

```powershell
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install --group dev .
Copy-Item brain\.env.example brain\.env
.\start.ps1   # sobe Ollama, memória, cérebro e a capivara no Godot
```

Memória (sem o `start.ps1`):

```bash
docker compose --env-file brain/.env up -d
python -m src.load_discoveries_into_memory
```

Chat e modo ao vivo:

```bash
python -m src.chat_with_capybara        # chat no terminal (--voz para falar e ouvir)
python -m src.live_capybara             # modo ao vivo
```

Testes e qualidade:

```bash
pytest
ruff check --extend-select S
ruff format --check
mypy
```

A CI (`.github/workflows/ci.yml`) roda os mesmos passos e as checagens de segurança do [`ci-templates`](https://github.com/MatheusPatricioo/ci-templates).

## Documentação relacionada

- [como-rodar.md](como-rodar.md) — instalação e execução
- [memoria-e-rag.md](memoria-e-rag.md) — memória e RAG
- [mcp.md](mcp.md) — servidor MCP
- [observabilidade.md](observabilidade.md) — traces no Langfuse
- [multiagente.md](multiagente.md) — pesquisadora, revisora e artista
- [multiagente-langgraph.md](multiagente-langgraph.md) — o mesmo fluxo em LangGraph, comparado nos evals
- [api.md](api.md) — API HTTP do RAG (FastAPI)
- [deploy.md](deploy.md) — imagem Docker e serviço da API
- [red-teaming-e-custo.md](red-teaming-e-custo.md) — defesa contra prompt injection, custo e latência
- [fine-tuning.md](fine-tuning.md) — experimento de LoRA e quando usar cada técnica
- [evals.md](evals.md) — avaliações
- [decisoes.md](decisoes.md) — decisões técnicas
- [protocol/](protocol/) — contrato WebSocket
