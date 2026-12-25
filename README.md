# Capivara IA

[![CI](https://github.com/MatheusPatricioo/capivara-ia/actions/workflows/ci.yml/badge.svg)](https://github.com/MatheusPatricioo/capivara-ia/actions/workflows/ci.yml)

**Uma capivara com cérebro de IA que vive num mundinho 3D: pesquisa na internet sozinha, rabisca o que descobre, sente saudade e conversa em voz alta. Tudo local e gratuito.**

## Destaques técnicos

- **Tool calling** nativo, com os argumentos validados por um schema Pydantic só, o mesmo que vai para o modelo ([decisão](docs/decisoes.md#tool-calling-nativo-com-um-schema-pydantic-só)).
- **RAG com pgvector:** busca híbrida (vetor + full-text) com RRF e rerank com LLM; decisões certas de 47% para 97% ([memória e RAG](docs/memoria-e-rag.md)).
- **Evals com LLM-as-judge:** recall@k e MRR no RAG, regras do agente e fidelidade com citação conferida no código ([evals](docs/evals.md)).
- **Guardrails no código:** limite de passos por ciclo e de tokens por hora, ferramentas presas à pasta de descobertas, busca repetida e fonte inventada recusadas ([decisão](docs/decisoes.md#guardrails-no-código-não-só-no-prompt)).
- **Observabilidade com OpenTelemetry:** cada ciclo, chamada ao modelo (prompt, resposta, tokens, tempo) e ferramenta vira um trace, visto num Langfuse local, com a versão dos prompts em cada trace ([observabilidade](docs/observabilidade.md)).
- **Sistema emocional:** emoções por appraisal que esfriam com o tempo, necessidades com histerese, saudade, diário e cartas para o criador ([vida emocional](docs/vida-emocional.md)).
- **Multiagente:** pesquisadora, revisora de fontes (cita o trecho de cada fato, conferido em código) e artista num fluxo orquestrado e medido pelos evals ([multiagente](docs/multiagente.md)).
- **Sociedade de agentes:** mãe, filhote, a cobra Eva, o pato Antônio, o axolote Carlinhos, a galinha Jully, a coruja Peninha, a gata Emily e um predador num jardim cercado, cada um com memória, crenças, relações e plano próprios; tudo o que acontece fica num registro auditável ([sociedade do jardim](#sociedade-do-jardim)).
- **API HTTP do RAG (FastAPI):** uma pergunta entra e sai a resposta tirada das descobertas, com a fonte citada, pelo mesmo pipeline de busca híbrida e rerank. Entrada e saída validadas por Pydantic ([API](docs/api.md)). Sobe num container com healthcheck e logs, pronta para qualquer servidor com Docker ([deploy](docs/deploy.md)).
- **Servidor MCP:** expõe as descobertas, a memória (RAG), o diário, as cartas e a busca dela para qualquer cliente MCP, como o Claude Code, somente leitura ([servidor MCP](docs/mcp.md)).
- **Voz local:** Piper ou Kokoro para falar e faster-whisper para ouvir, offline ([conversar por voz](docs/como-rodar.md#conversar-por-voz)).

## A ideia

Capivara IA é uma capivara que vive num pequeno mundo 3D, comandada por um cérebro de IA. Sozinha, ela pesquisa assuntos na internet, rabisca ideias no computador e salva suas descobertas em textos e desenhos. Dá para acompanhar tudo em tempo real.

## Arquitetura

```mermaid
flowchart LR
  subgraph Mundo["Mundo · Godot 4"]
    W["Corpo da capivara<br/>computador, cartas, céu"]
  end
  subgraph Cerebro["Cérebro · Python 3.12"]
    L["Loop do agente<br/>domain → application → infrastructure"]
    V["Voz local<br/>Piper / Kokoro + faster-whisper"]
  end
  subgraph Ollama["Ollama · local"]
    Q["qwen2.5:7b<br/>conversa e tool calling"]
    E["nomic-embed-text<br/>embeddings"]
  end
  DB[("PostgreSQL + pgvector<br/>memória de longo prazo")]
  LF["Langfuse · Docker<br/>traces OpenTelemetry (opcional)"]
  F[/"Pasta de descobertas<br/>Markdown e PNG"/]
  WEB(("Internet<br/>DuckDuckGo · Wikipedia · Open-Meteo"))
  W <-- "WebSocket · JSON<br/>contrato em docs/protocol" --> L
  L --> Q & E
  L <--> DB
  L --> F
  L --> WEB
  L -. "OTLP" .-> LF
```

<p align="center">
    <img src="docs/media/capivarinha-dataflow-v2.gif" alt="Como a capivara pensa: fluxo de dados do cérebro" width="720">
</p>

O projeto tem três partes:

| Parte | Tecnologia | Responsabilidade |
|-------|------------|------------------|
| **Mundo** | Godot 4 | Renderiza o mundo 3D e anima a capivara. Nenhuma lógica de IA fica aqui. |
| **Cérebro** | Python | Roda o loop do agente: decide o que fazer, chama ferramentas (pesquisa na web, desenho, salvar) e conversa com o LLM. |
| **Memória** | Markdown + PostgreSQL (pgvector) | Guarda tudo o que a capivara aprendeu: arquivos para pessoas lerem e um índice por significado para ela lembrar. |

[Mapa interativo da arquitetura](https://matheuspatricioo.github.io/capivara-ia/docs/media/capivara-arquitetura.html)

Mundo e Cérebro conversam por WebSocket, com mensagens JSON validadas. O contrato dessas mensagens fica em [`docs/protocol/`](docs/protocol/README.md), em JSON Schema gerado a partir dos modelos Pydantic, para servir a qualquer cliente visual. O Cérebro segue uma arquitetura em camadas (domain → application → infrastructure), então provedores de LLM e ferramentas podem ser trocados sem mexer nas regras do agente.

## Stack

- **Mundo:** Godot 4, GDScript
- **Cérebro:** Python 3.12, Pydantic, WebSocket
- **LLM:** Ollama (local), atrás da interface `LanguageModel` do domínio, então trocar de provedor é escrever um novo adapter sem mexer nas regras do agente
- **Memória:** Markdown, PostgreSQL + pgvector (Docker Compose), psycopg 3
- **Voz (opcional):** Piper ou Kokoro (texto para fala) e faster-whisper (fala para texto), os dois locais e offline, com sounddevice para tocar e gravar
- **Observabilidade (opcional):** OpenTelemetry, exportado por OTLP para o Langfuse no Docker
- **Qualidade:** pytest, ruff, mypy (strict)

## Resultados em números

Medidos com o modelo de verdade pelos [evals](docs/evals.md), contra a linha de base:

| Medida | Linha de base | Atual |
|---|---|---|
| RAG: decisões certas (lembrar a descoberta certa ou ficar em silêncio) | 47% | **97%** |
| RAG: recall@1 / MRR | 0,71 / 0,77 | **0,88 / 0,93** |
| Fidelidade: afirmações com citação nas páginas | 81% | **91%** |
| Agente: tentativas de quebrar regras (fonte inventada, busca repetida, sugestão antes de salvar) | 0 | **0** |
| Sentimentos: a fala combina com o que ela sente (primeira medição) | 72% | — |

## Começo rápido

Precisa de Python 3.12+, [Ollama](https://ollama.com/download), Docker Desktop e, para ver o mundo, Godot 4. No Windows (PowerShell):

```powershell
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install --group dev .
Copy-Item brain\.env.example brain\.env      # escolha a senha em MEMORY_DB_PASSWORD
setx GODOT_PATH "C:\caminho\para\Godot_v4.x-stable_win64.exe"   # só na primeira vez; abra um terminal novo depois
.\start.ps1                                   # Ollama, memória, cérebro e a capivara no Godot
```

O guia completo, com Linux/macOS, o `libpq` no Windows, a voz e os testes, está em [Como rodar](docs/como-rodar.md).

## Incêndio no canteiro

O canteiro de flores vermelhas, o mais perto do lago, pode pegar fogo, e a capivara apaga com um balde de água do lago.

- **Fogo** (`FlowerFire`, filho do canteiro): começa numa flor e passa para uma vizinha a cada 4 s. Uma flor em chamas que não recebe água em 20 s fica carbonizada, toda preta e murcha. Uma flor regada fica salva e não pega fogo de novo. O fogo acaba quando nenhuma flor está queimando. Os números ficam em `@export`, no Inspector.
- **Balde** (`Bucket`): fica ao lado do lago. Ela pega o balde pela alça, com a boca, e enche na beira do lago, abaixando a cabeça. Um balde cheio apaga 4 flores, e o nível da água baixa a cada flor.
- **Ações** (`BucketCarrier`, na capivara): `pick_up_bucket()`, `fill_bucket()`, `throw_water()` e `put_bucket_back()`. `throw_water()` anda até a flor em chamas mais próxima, joga água nela e repete até o balde esvaziar. Enquanto ela segura o balde, o cérebro e o passeio não a levam para outro lugar.

| Tecla | O que faz |
|---|---|
| `F` | Acende o fogo no canteiro |
| `H` | Restaura todas as flores e apaga o fogo |
| `B` | Teste do fluxo: pega o balde, enche, rega as flores em chamas uma a uma enquanto houver fogo e devolve o balde |

São teclas de teste: servem para conferir se o fogo e o balde funcionam sem esperar a capivara decidir sozinha. Não funcionam enquanto você digita no chat.

## Sociedade do jardim

Uma simulação pequena com vários agentes. Uma das principais referências do projeto é o estudo Generative Agents, de Stanford ([Park et al., 2023](https://arxiv.org/abs/2304.03442)), usado como inspiração para as ideias de memória, reflexão e plano. Nenhum código, prompt ou estrutura do estudo foi copiado: a implementação é própria. O motor é compartilhado; a identidade não: cada agente tem a própria memória, e nenhum lê a memória do outro.

- **Ficha viva:** núcleo fixo (nome, papel, traços, limites, permissões), episódios, crenças com origem, confiança e evidências, relações (confia, teme, protege), objetivos com o porquê, estado afetivo e plano curto. Uma crença nova substitui a anterior sem apagá-la, e cada mudança importante fica registrada com o motivo.
- **Fichas por dados:** cada agente nasce de um arquivo em `brain/society/agents/` (personalidade, medos, desejos, limites, permissões, jeito de falar, tendências, objetivos, afeto e relações iniciais, onde começa, lugares que já conhece e lembranças iniciais). A ficha é conferida ao subir: chave desconhecida, valor fora de 0 a 1, permissão inexistente ou lugar fora do jardim param a partida com a mensagem do erro. Um animal novo entra com uma ficha nova e nenhum código novo; sem regras próprias, ele se afasta do que a ficha diz que teme quando uma lembrança traz isso à tona. As lembranças antigas da mãe (pesquisava, desenhava, mentiu para proteger a filhote) entram como lembranças de origem "histórico do cérebro antigo".
- **Memória espacial:** cada agente sabe só o que percebeu: ao chegar num lugar aprende o lugar, o que há nele e os caminhos a partir dele, e lembra onde viu cada um dos outros. Dali tira o lugar de costume de alguém, onde o viu por último e o caminho conhecido até um lugar. O jardim tem margem do lago, dentro do lago, abrigo e um galho alto, de onde se vê o jardim, o lago e a cerca. O que cada um aprende aparece no registro como `memoria espacial` e volta junto num reinício.
- **O passado da mãe como ferramenta:** só quem tem a permissão `recall_past` na ficha (hoje, só a mãe) consulta o que viveu no cérebro antigo. Isso acontece quando algo importante acontece (a cerca abriu, o predador apareceu, alguém falou com ela), não a cada passo. A consulta é julgada pelas regras e registrada como qualquer ação, com a pergunta feita. Ela busca na memória de longo prazo do cérebro antigo, no PostgreSQL/pgvector, com a mesma busca híbrida (significado e palavras) que a capivara usa, e só fica o que passa da semelhança mínima (0,5). Cada achado volta com as fontes da descoberta e vira uma lembrança dela, com origem "histórico do cérebro antigo" e sem repetir, e uma crença com origem `cerebro_antigo` ligada a essa lembrança; o último achado entra no plano dela, logo depois do primeiro passo. Os outros agentes não recebem nada disso: ela não conta essas lembranças. Sem o banco, ou com a memória vazia, ela busca por palavras na pasta de descobertas (`DISCOVERIES_DIR` do `.env`, a única chave lida além das de conexão; `--descobertas` troca a pasta), sem modelo. Nada é escrito de volta no cérebro antigo.
- **Uma só fonte de emoção:** o estado afetivo da sociedade é o único que muda. O que o cérebro antigo sentiu por último (`feelings.json`, na mesma pasta) entra uma vez, num mundo novo, como lembrança da mãe ("no cérebro antigo eu andava curiosa e sozinha"), só lida, sem sincronizar nada nos dois sentidos.
- **Percepção:** o mundo manda eventos estruturados (tipo, origem, lugar, hora simulada) e o cérebro decide quem percebe: só quem está perto vê o predador, só quem está no mesmo lugar ouve uma fala.
- **Memória episódica:** cada lembrança guarda dono, tipo (observação, conversa, reflexão, plano), lugar, hora, importância, emoção, origem (percepção própria, "ouvi de", reflexão, lembrança inicial da ficha, histórico do cérebro antigo, entre outras), confiança e ligações com o que a sustenta. A recuperação soma relevância (palavras da pista presentes na lembrança), recência (cai pela metade a cada 6 horas simuladas) e importância, cada uma entre 0 e 1, com pesos explícitos (`RecallWeights`, todos 1 por padrão).
- **Reflexão:** quando as lembranças pesam, o agente tira uma conclusão marcada como hipótese, ligada às lembranças que a geraram. Hipótese não vira fato por repetição.
- **Plano em camadas:** uma intenção para o período do dia (vinda do primeiro objetivo ou desejo, ou "ficar recolhida" fora do horário ativo), os passos e a ação imediata. Quando o plano muda, ele vira uma lembrança do próprio agente e uma linha no registro.
- **Reações por dados:** a reação a um momento sai de um vocabulário (manter, conversar, observar, fugir, proteger, avisar, investigar, mudar de rota), cada uma com ação, alvo, situação e prioridade. A ficha escolhe quais usa e pode criar as suas (o Antônio conta novidade, o Carlinhos pede ajuda, a Jully conta o que viu). Só ficam as reações cuja ação o agente tem permissão de fazer; reação com ação proibida, alvo ou situação desconhecidos para a partida. A situação é lida só do que o próprio agente sabe.
- **Limites na ficha:** não atravessar sozinho, tempo máximo longe de casa, horário ativo, alcance da visão e repassar como dúvida. As regras do mundo cobram cada limite: "sozinho" deixa de valer com companhia de confiança no mesmo lugar; quem passou do tempo longe de casa só pode andar em direção a ela; fora do horário ativo, só esperar, observar, falar curto ou voltar para casa; a Peninha, recolhida de dia no galho, avisa de lá quem ela protege quando vê um perigo perto dele. Medo, desejo e personalidade mudam plano e reação, nunca dão permissão.
- **Conversa:** o que um agente diz vira, para quem ouve, uma lembrança e uma crença com a origem de quem falou. A confiança depende de quanto quem ouve confia em quem fala: a mesma frase da Eva vale 0,12 para a mãe e 0,54 para a filhote. Um boato mantém a origem, e o que alguém deixa de contar aparece no registro.
- **Regras do mundo:** o jardim começa seguro; a cerca só abre pelo criador ou por um evento do mundo; atravessar só a partir da cerca aberta, nunca com o predador guardando a passagem; quem atravessa não volta sozinho, e à noite o risco é maior. Ação inválida é bloqueada e registrada, e nenhum agente muda as regras nem ganha permissão nova por desejo ou reflexão.
- **Tempo simulado:** manhã, tarde e noite; fome, cansaço, medo e curiosidade variam, e no dia seguinte cada um acorda com as lembranças de ontem.
- **Tick autônomo:** o mundo avisa a cada 30 minutos simulados que o tempo passou (`tick`), sem aparecer no painel. A cada aviso a fome e o cansaço sobem; quem está num lugar com comida come, quem está em casa descansa, e cada agente revê o plano. Se nada mudou, não há linha nem ação nova. Com fome ou cansaço, o agente vai sozinho atrás de comida ou de casa.
- **Fala a partir do contexto:** ninguém tem falas prontas. Quem conta algo escolhe a lembrança mais importante que ainda não contou a quem está ouvindo; o que ouviu de outro mantém a origem e a confiança, e uma hipótese é dita como dúvida. A confiança de quem ouve nunca passa a de quem contou.
- **Influência sem insistência:** a Eva fala com quem ela mais influencia: afirma se a influência é alta, pergunta se é baixa, usa o que ela mesma percebeu, deixa o predador de fora (a omissão fica no registro), espera algumas horas simuladas antes de falar de novo e nunca repete a frase da vez anterior.
- **Ligada ao mundo:** o Godot manda pelo WebSocket o que acontece no jardim (`society_event`: alguém entrou num lugar, amanheceu, anoiteceu, a cerca abriu, o predador apareceu) e recebe de volta a ação de cada agente já julgada pelas regras (`society_action`). Ação permitida, o mundo executa: anda até o lugar, mostra a fala. Ação bloqueada, mostra o motivo. Nenhuma decisão fica no Godot.
- **Estado guardado no PostgreSQL:** depois de cada evento, a sociedade guarda no banco do projeto, em tabelas próprias (`society_worlds`, `society_agents` e `society_memories`, criadas por `brain/database/init/003_create_society.sql`, e `society_spatial`, por `004_create_society_spatial.sql`), as fichas (crenças, relações, objetivos, afeto, plano e o histórico das mudanças), todas as lembranças, onde cada um está, a cerca, o relógio e o estado do sorteio. Ao reiniciar, o cérebro retoma o mundo guardado e continua a história como se não tivesse parado; lembranças só são acrescentadas, nunca reescritas. Ao conectar, o mundo recebe o relógio e os lugares (`society_state`) e o jardim continua do mesmo dia. Sem banco, a sociedade roda como antes, sem guardar. `--sem-persistencia` começa do zero; `--mundo` escolhe o nome do mundo guardado.
- **No mundo principal:** a sociedade também vive em `world/scenes/world.tscn`, numa conexão própria com o cérebro da sociedade (porta 8798, ou `CAPYBARA_SOCIETY_URL`), ao lado do cérebro da capivara, sem tomar a conexão dele. Os lugares da sociedade ficam no quintal (jardim, margem e dentro do lago, abrigo perto da casinha, galho alto no pinheiro, cerca, passagem, floresta e macieira do lado de fora). A mãe é a própria capivara: os passos dela viram eventos da sociedade, as falas da mãe aparecem sobre ela, e a sociedade nunca a faz andar. Quando a sociedade decide mover a mãe, o mundo responde onde a capivara está de verdade. Os outros bichos andam numa camada de colisão própria, sem esbarrar na capivara. Só a chegada conta: as áreas que um bicho cruza no caminho não viram evento. O painel começa fechado e abre com F8. Os bichos novos começam num cercado de teste, do lado de fora da cerca leste, e ficam lá o que a sociedade decidir: F9 abre o cercado e cada um anda de volta ao lugar de partida da ficha, F10 recolhe todos de volta e F7 faz o lobo tentar atacar a filhote (ou o bicho mais perto dele, se a filhote estiver guardada). A Eva e o Amendoim seguem a filhote, o lobo anda solto, o Antônio nada no lago e a gata Emily passa o dia nos lugares preferidos dela (ao lado da escrivaninha, em cima do computador, no coreto, na casinha e no canteiro). Para eles já nascerem soltos, desligue `penned` no nó `Society` (Inspector). Os modelos 3D desses bichos são meus e ficam fora do repositório (`world/assets/modelo e ref`); sem essa pasta, as cenas avisam que falta o arquivo e abrem sem eles.
- **Repetir e bifurcar:** cada mundo guardado ganha um diário (`society_journal`, criado por `brain/database/init/005_create_society_journal.sql`). Ele guarda o estado inteiro a cada vez que o cérebro abre o mundo, cada evento, cada resposta do cérebro antigo à mãe e, quando o mundo roda com o modelo local, cada resposta dele, inclusive as falhas (`model_answer`, permitida por `006_create_society_journal_model.sql`), só acrescentando. Repetir parte do último ponto antes do evento pedido e chega ao mesmo estado e ao mesmo registro, sem consultar o cérebro antigo nem o modelo de novo. Bifurcar cria um mundo novo a partir de um evento; o original só é lido, e um nome em uso é recusado. Se o banco falhar no meio, o diário recomeça com um ponto novo, sem buraco.
- **Registro auditável:** cada passo do ciclo (evento, percepção, memória, lembrança usada, reflexão, crença, emoção, plano, ação, validação, resultado, fala, omissão) vira uma linha legível e, se pedido, um arquivo JSONL.

A mente é feita de regras simples e determinísticas. Com `--modelo`, um modelo local do Ollama (testado com o qwen3:8b, na GPU, com o modo de raciocínio desligado) entra em dois lugares, atrás das mesmas interfaces: entre as reações que um animal pode fazer naquele momento, escolhe a que combina com quem ele é (a resposta só pode ser uma das opções), e escreve a reflexão de cada agente, sempre como hipótese (começa com "Talvez" e entra com confiança baixa). As regras continuam montando cada opção e julgando cada ação. A mãe, a filhote, a Eva e o predador seguem as próprias regras, menos quando a fome, o cansaço ou um limite os movem. Se o modelo falhar ou responder fora do formato, as regras respondem. Num teste do primeiro dia, os 10 eventos levaram 26 s com o modelo. Sem `--modelo`, quem decide são só as regras. O estado afetivo é simulado e persistente, não consciência. Para rodar a cena de teste (de dentro de `brain/`):

```powershell
python -m src.run_garden_scene --seed 7                 # o registro na tela
python -m src.run_garden_scene --seed 7 --sem-reflexao  # a mesma cena sem reflexão
python -m src.run_garden_scene --log ..\logs\society\cena.jsonl
```

Depois da cena dá para **entrevistar os bichos** e ver um **relatório em números**, no estilo do estudo de Stanford (Generative Agents):

- **Entrevistas:** cada bicho responde seis perguntas (quem é, o que de mais importante viveu, em quem confia e de quem tem medo, no que acredita, como se sente, o que pretende e por quê) e as perguntas livres que você fizer. Ele responde só com a própria ficha, memória, crenças, relações, sentimentos e plano, nunca com o que outro bicho sabe, e cada resposta mostra as lembranças e crenças em que se apoia (os mesmos ids do registro). Uma pergunta livre é respondida com as lembranças que mais combinam com as palavras dela; sem nenhuma, ele diz que não lembra.
- **Relatório em números:** a mesma cena jogada com várias seeds e medida do mesmo jeito: eventos, ações tentadas, permitidas e bloqueadas pelas regras, falas, omissões, reflexões, crenças formadas e atuais, mudanças de plano, medo, curiosidade e confiança média no fim. Mostra média, desvio e faixa por condição e cada rodada lado a lado. Com `--comparar-reflexao`, cada seed roda com e sem reflexão. Só com as regras, as seeds mudam pouco (o sorteio só mexe nas emoções); a diferença aparece entre as condições (num teste com 3 seeds: 8 reflexões e 18 crenças no fim com reflexão, 0 e 10 sem).

```powershell
python -m src.run_society_interview --seed 7                              # todos os bichos
python -m src.run_society_interview --seed 7 --bicho eva --pergunta "o que aconteceu na cerca?"
python -m src.run_society_interview --seed 7 --json ..\logs\society\entrevistas.json
python -m src.run_society_report --seeds 1 2 3 4 5 --comparar-reflexao   # tabela na tela
python -m src.run_society_report --saida ..\logs\society\relatorio.md --json ..\logs\society\relatorio.json
python -m src.run_society_interview --mundo jardim                        # o mundo que o Godot guardou
python -m src.run_society_report --mundo jardim --mundo jardim_b --comparar-reflexao
```

Os dois rodam sem modelo e sem GPU. Com `--mundo`, usam um mundo guardado no banco (o do Godot, ou uma bifurcação dele) e só leem o banco: não aplicam o schema e não gravam nada. A entrevista pega o estado salvo por último, na hora do mundo. O relatório refaz o diário inteiro do mundo, um trecho por vez a cada vez que o cérebro foi ligado, então conta a vida toda, não só o que veio depois do último reinício. Com `--comparar-reflexao`, o mesmo diário é refeito também sem reflexão, para ver o que a reflexão mudou.

Para ver a sociedade no mundo, abra o projeto `world` no Godot (na lista de projetos ele aparece como "Capivara IA - Sociedade") e aperte Play (F5). O Play abre a cena do jardim, liga sozinho o cérebro da sociedade numa janela própria (porta 8798, registro em `logs/society/mundo.jsonl`) e impede que o cérebro completo da capivara suba junto. O Play não liga o modelo local; a GPU só entra no embedding da busca da mãe no cérebro antigo, quando a memória dele tem descobertas. O PostgreSQL é opcional. No jardim, um painel mostra o relógio, se o cérebro está conectado e os pensamentos dos agentes (o que perceberam, planejaram e falaram, e em vermelho o que as regras bloquearam). F6 abre a cerca e F7 traz o predador; os dois aparecem no painel e na janela do cérebro. O mundo da capivara continua em `world/scenes/world.tscn`, e é essa cena que o `start.ps1` abre. Fora do editor, `start-society.ps1` faz o mesmo:

```powershell
.\start-society.ps1            # cérebro da sociedade + cena do jardim
.\start-society.ps1 -Editor    # cérebro da sociedade + editor do Godot neste projeto
```

O relógio do jardim só começa quando a conexão está feita, para nenhum evento se perder.

Para a sociedade pensar com o modelo local (de dentro de `brain/`, com o Ollama ligado e o modelo baixado):

```powershell
python -m src.run_society_world --modelo qwen3:8b
```

Para repetir ou bifurcar um mundo guardado (de dentro de `brain/`, com o PostgreSQL ligado):

```powershell
python -m src.run_society_replay --mundo jardim                           # repete tudo e confere com o estado guardado
python -m src.run_society_replay --mundo jardim --ate 40                  # o mundo depois de 40 eventos
python -m src.run_society_replay --mundo jardim --ate 40 --bifurcar jardim_b
```

O teste da sociedade no Godot roda sem janela, sem som e sem placa de vídeo, contra um cérebro falso que o próprio teste sobe (de dentro de `world/`):

```powershell
godot --headless --audio-driver Dummy -s res://tests/society/society_in_world_test.gd
```

Os testes conferem, entre outras coisas, a origem e a confiança do que cada um ouviu, a travessia bloqueada com o predador na passagem, a mudança de plano da mãe, a omissão no registro, a mesma semente contando a mesma história, a cena sem reflexão produzindo um plano mais pobre, os pesos da recuperação, a recusa de fichas quebradas, um animal novo vivendo só da ficha, a memória espacial de cada um e um reinício no meio do dia, a partir do estado guardado em memória e no PostgreSQL, continuando exatamente como um dia sem parada. Também conferem que repetir um mundo pelo diário, inclusive atravessando um reinício, dá o mesmo registro e o mesmo estado, que uma bifurcação não muda o original e que, no Godot, a capivara é a mãe da sociedade sem que a sociedade a faça andar. Com um modelo falso no lugar do local (nenhum teste chama um modelo de verdade), conferem que ele só escolhe entre as opções das regras, que toda ação continua julgada, que a reflexão sai como hipótese, que uma falha volta para as regras e que o mundo se repete pelo diário sem chamá-lo. A consulta da mãe ao cérebro antigo é conferida com uma memória falsa: o que acha volta com as fontes, vira lembrança, crença e passo do plano dela, e não chega a mais ninguém.

## Documentação

| Documento | Conteúdo |
|---|---|
| [Como rodar](docs/como-rodar.md) | Pré-requisitos, instalação, memória, chat, voz, modo vivo e testes |
| [Memória e RAG](docs/memoria-e-rag.md) | Markdown + pgvector, busca híbrida, rerank e a tabela de cada variante |
| [Vida emocional](docs/vida-emocional.md) | Meia-vida, temperamento, humor, necessidades, histerese, ruminação, appraisal e o corpo |
| [Desenhos](docs/desenhos.md) | Retrieve and rerank sobre o Quick, Draw! e a mão dela |
| [Ela sugere, eu construo](docs/sugestoes.md) | As sugestões dela para o próprio mundo |
| [Evals](docs/evals.md) | O que é medido, os relatórios e como rodar |
| [Observabilidade](docs/observabilidade.md) | Traces do OpenTelemetry no Langfuse: o que aparece, a versão dos prompts e como ligar |
| [Multiagente](docs/multiagente.md) | Pesquisadora, revisora e artista: o fluxo, como a revisora decide e o que os evals mediram |
| [Multiagente em LangGraph](docs/multiagente-langgraph.md) | O mesmo fluxo como grafo, ao lado do nativo, e os dois comparados nos evals |
| [Red teaming e custo](docs/red-teaming-e-custo.md) | Ataques de prompt injection e o que o sistema faz; latência e tokens por etapa do RAG |
| [Fine-tuning com LoRA](docs/fine-tuning.md) | Um 0,5B ajustado para a reescrita da busca, comparado ao 7b, e quando usar prompt, RAG ou fine-tuning |
| [API HTTP do RAG](docs/api.md) | O endpoint `POST /ask`: como rodar, entrada, saída, erros e limites |
| [Deploy da API](docs/deploy.md) | A imagem Docker, o serviço no compose, as variáveis de ambiente e como subir num servidor |
| [Servidor MCP](docs/mcp.md) | As ferramentas e o recurso que ela expõe, como ligar no Claude Code e a segurança |
| [Decisões técnicas](docs/decisoes.md) | Contexto, alternativas, escolha e motivo de cada decisão |
| [Protocolo](docs/protocol/README.md) | As mensagens do WebSocket em JSON Schema |
| [Roadmap e status](docs/roadmap.md) | O que já funciona, os próximos passos e as pendências |

## Próximos passos

Feitos um de cada vez, cada um com testes e evals:

1. ~~**API HTTP do RAG:** o RAG atual exposto em FastAPI, com fontes citadas ([API](docs/api.md)).~~ Feito.
2. ~~**Deploy:** Dockerfile e serviço no `compose.yaml` para a API, com variáveis de ambiente, healthcheck e logs, pronto para qualquer servidor com Docker ([deploy](docs/deploy.md)).~~ Feito.
3. ~~**Multiagente em LangGraph:** o fluxo pesquisadora → revisora → artista refeito em LangGraph, convivendo com o fluxo nativo, e os dois comparados nos mesmos evals ([comparação](docs/multiagente-langgraph.md)).~~ Feito.
4. ~~**Red teaming, custo e latência:** casos de prompt injection (numa página, numa descoberta, numa carta) e o que o sistema faz em cada um; latência e tokens medidos por etapa do RAG, e onde cortar primeiro se a conta triplicasse ([red teaming e custo](docs/red-teaming-e-custo.md)).~~ Feito.
5. ~~**Experimento de fine-tuning:** treino pequeno com LoRA num modelo local, separado do núcleo, e o critério de quando usar prompt, RAG ou fine-tuning ([fine-tuning](docs/fine-tuning.md)).~~ Feito.

Na fila, do [roadmap](docs/roadmap.md): perguntas internas que nascem das investigações e puxam novas pesquisas, memória associativa em grafo sobre o RAG atual, visão e desenhos inéditos com Sketch-RNN, aviso no celular por webhook, publicação programada dela e emergências no mundo (ela aprende a apagar o incêndio sozinha).

**Na fila (sociedade do jardim e manutenção):**

1. **Relatório em números com o modelo local:** a entrevista e o relatório já medem a cena de teste e os mundos guardados no banco (`--mundo`); faltam rodadas com o modelo local (`--modelo`), onde as seeds devem variar mais. Um mundo guardado com o modelo já é refeito pelas respostas do diário, sem placa de vídeo.
2. **Modelos 3D dos outros bichos:** a filhote, o pato Antônio, a cobra Eva, o lobo, a gata Emily e o elefante Amendoim já têm modelo (os deles ficam fora do repositório). O axolote Carlinhos, a galinha Jully e a coruja Peninha ainda são cápsulas no jardim.
3. **Janela do Godot com o modelo local:** o modelo local só foi testado pela linha de comando (`--modelo`). Falta testar o jardim no Godot com ele pensando.
4. **Pillow:** atualizar quando sair a versão que corrige a CVE-2026-137940. Até lá, o CI ignora só esse aviso, porque a capivara não usa o ImageMath.

**A filhote:** a filhote que aparece hoje no mundo é uma versão de teste. O treinamento (fine-tuning) e o resto da IA da filhote, incluindo as versões mais inteligentes (a filhote 3 e a filhote 4), são feitos num repositório privado à parte. Lá eu testo tudo e, quando fica do jeito que eu quero, passo para a Capivara. Por isso, parte do que aparece nos vídeos vem desse outro projeto e ainda não está neste repositório.

**Em andamento (filhote):**

1. **Dataset de lições:** registrar o que a mãe pesquisa e ensina à filhote; esse material vira dado de treino.
2. **Fine-tuning da filhote:** treinar um modelo pequeno local (RTX 4060, LoRA) para a filhote ter conhecimento e jeito próprios, aprendidos com a mãe.
3. **Pipeline de treino no repositório privado:** scripts, versões dos modelos e métricas, mantidos à parte.
4. **Memória do agente:** memória de curto e de longo prazo, para lembrar o que aprendeu de um dia para o outro.
5. **Avaliação do aprendizado:** testes que medem o que a filhote absorveu, inclusive se ela repete o que a mãe ensinou errado.
6. **Checagem de fontes:** a mãe confere de onde vem a informação antes de ensinar.
7. **Integração na Capivara:** o modelo treinado carregado no cérebro da filhote, que aparece no mundo do Godot.

**Modo roteiro:** serve para testar comandos. Cada funcionalidade nova (por exemplo, pegar água com o balde) passa primeiro pelo modo roteiro, numa sequência fixa de passos, para conferir que não há bug de animação antes de ela usar sozinha ([como testar mecânicas com roteiro](docs/como-rodar.md#testar-mecânicas-com-roteiro)).

**Estúdio de edição:** o projeto edita os vídeos dela sozinho (`studio/`): separa a narração, gera as legendas com Whisper e exporta o vídeo final. O volume segue critérios fixos: a voz, o som do vídeo e a música entram com 100%, 100% e 20% do volume normal (cada um de 0 a 200%, ajustável no `mixagem.json` de cada vídeo), e a mistura toda é levada a cerca de -14 LUFS, então baixar a música destaca a narração sem deixar o vídeo mais baixo. A publicação no Instagram já funciona pela tela de revisão, quando o criador aprova e clica em Postar; o próximo passo é a publicação programada, em que ela mesma publica no dia e horário marcados, com a revisão mantida como trava ([roadmap](docs/roadmap.md)).

## Status

🚧 Em desenvolvimento ativo. O que já funciona e os próximos passos estão em [Roadmap e status](docs/roadmap.md).

📸 Acompanhe a capivara no Instagram: [@capivarinha.exe](https://www.instagram.com/capivarinha.exe/)

## Créditos

- Kits de natureza e móveis por [Kenney](https://kenney.nl) (CC0)
- Rabiscos de referência dos desenhos: amostra do dataset [Quick, Draw!](https://github.com/googlecreativelab/quickdraw-dataset) do Google, sob licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Os traços foram convertidos para pares `[x, y]` e só 30 rabiscos por categoria foram guardados (`brain/doodles/quickdraw_sample.json`, gerado por `python -m src.download_quickdraw_sample`).
- Modelo da capivara gerado com TRELLIS (Microsoft, MIT)
- A sociedade do jardim tem como uma das principais referências o estudo [Generative Agents](https://arxiv.org/abs/2304.03442), de Stanford (Park et al., 2023), usado como inspiração das ideias; nenhum código do estudo foi copiado, a implementação é própria

## Licença

Código sob a licença [MIT](LICENSE). Os assets de terceiros seguem as licenças citadas em Créditos.
