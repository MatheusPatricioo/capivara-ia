# Deploy da API do RAG

A [API HTTP do RAG](api.md) roda num container Docker, pronta para subir em qualquer servidor com Docker e Docker Compose. Este documento não escolhe provedor de hospedagem.

## O que tem

| Arquivo | Papel |
|---|---|
| `Dockerfile` | A imagem da API: Python 3.12 slim, só as dependências principais do `pyproject.toml`, o código de `brain/src` e os prompts. Sem o mundo 3D, o estúdio e os extras de voz |
| `.dockerignore` | Lista do que **pode** entrar na imagem; todo o resto fica fora, principalmente o `brain/.env` com as senhas |
| `compose.yaml` | O serviço `rag-api`, no perfil `api`, ao lado do banco `memory-db` |

Detalhes da imagem e do serviço:

- **Usuário sem privilégio:** o processo roda como `capybara`, não como root.
- **Camadas:** as dependências ficam numa camada própria. Mudar o código não reinstala tudo.
- **Healthcheck:** o Docker chama `GET /health` a cada 15 s e marca o container como `healthy` ou `unhealthy` (`docker ps` mostra).
- **Ordem de subida:** a API só sobe depois que o banco responde ao próprio healthcheck (`depends_on` com `service_healthy`).
- **Logs:** a API escreve no terminal (stderr), junto com as linhas do uvicorn, então `docker logs` mostra tudo. O Docker guarda no máximo 3 arquivos de 10 MB, e o disco não enche.
- **Rede:** a porta é publicada só em `127.0.0.1`, como a do banco, porque a API não tem autenticação.

## Subir localmente

Precisa do Ollama rodando na máquina, com os modelos do `brain/.env` (o de conversa e o de embeddings).

```powershell
docker compose --env-file brain/.env --profile api up -d --build
```

O perfil `api` existe para que o comando de sempre (`docker compose --env-file brain/.env up -d`) continue subindo só o banco.

Conferir:

```powershell
docker ps --filter name=capybara-rag-api     # STATUS deve mostrar (healthy)
docker logs -f capybara-rag-api              # logs ao vivo
Invoke-RestMethod http://127.0.0.1:8000/health
```

Parar só a API: `docker compose --env-file brain/.env --profile api stop rag-api`.

## Variáveis de ambiente

O container lê o mesmo `brain/.env` do cérebro (`env_file`), então as variáveis do pipeline (`OLLAMA_MODEL`, `MEMORY_RERANK`, `MEMORY_SEARCH_MODE`, `MEMORY_RECALL_MIN_SIMILARITY`...) valem como no modo vivo. O compose troca só o que muda dentro da rede dos containers:

| Variável | Valor no container | Por quê |
|---|---|---|
| `API_HOST` | `0.0.0.0` | Dentro do container, escutar só em `127.0.0.1` deixaria a porta publicada sem resposta. Quem acessa é decidido pela porta publicada |
| `API_PORT` | `8000` | Porta fixa dentro do container. O `API_PORT` do `.env` escolhe a porta **na máquina** |
| `MEMORY_DB_HOST` | `memory-db` | O nome do serviço do banco na rede do compose |
| `MEMORY_DB_PORT` | `5432` | A porta do banco dentro da rede, não a publicada na máquina |
| `OLLAMA_BASE_URL` | `API_OLLAMA_BASE_URL`, ou `http://host.docker.internal:11434` | O Ollama roda na máquina, fora do compose |

Obrigatórias no `brain/.env`: `MEMORY_DB_PASSWORD` (o compose recusa subir sem ela) e os modelos do Ollama. Opcionais: `API_PORT` (padrão `8000`) e `API_OLLAMA_BASE_URL`, quando o Ollama estiver em outro endereço (outro servidor ou outro container).

Todo o `brain/.env` entra como variável de ambiente no container, inclusive chaves de provedores que a API não usa. Para um servidor compartilhado, vale um arquivo `.env` só com o que a API precisa.

## Num servidor

O mesmo comando sobe a API em qualquer máquina com Docker:

1. Copie o repositório e um `brain/.env` próprio do servidor.
2. Instale o Ollama e baixe os modelos, ou aponte `API_OLLAMA_BASE_URL` para onde ele estiver.
3. Rode o `docker compose ... --profile api up -d --build`.

No Docker Desktop o `host.docker.internal` já existe. Num Linux, o compose cria esse nome com `extra_hosts: host-gateway`.

Para abrir a API para fora da máquina, a porta continua em `127.0.0.1`: o caminho é um proxy reverso com HTTPS e autenticação na frente, que fica fora deste repositório.

## Limites conhecidos

- **O healthcheck diz se o processo responde, não se o banco e o Ollama estão no ar.** Foi uma escolha: se o Ollama da máquina para, o container não está quebrado, e reiniciá-lo não resolve. A falta do banco ou do modelo aparece em cada pergunta como `503`, e no `docker logs`.
- **O primeiro build baixa a imagem do Python e as dependências.** Os builds seguintes reaproveitam a camada das dependências.
- **As dependências não têm versão travada.** Um build futuro pode trazer versões mais novas. Um arquivo de lock resolveria isso, mas o projeto ainda não usa um.
