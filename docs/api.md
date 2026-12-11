# API HTTP do RAG

A memória da capivara virou uma API: você manda uma pergunta e recebe uma resposta tirada das descobertas dela, com a fonte citada. A API é uma porta HTTP para o mesmo pipeline do modo vivo ([memória e RAG](memoria-e-rag.md)), que não foi reescrito.

## Como funciona

1. **Recuperar e decidir:** a pergunta passa pelo pipeline atual, com busca híbrida (vetor + full-text), RRF e rerank com LLM. O rerank escolhe a descoberta que é mesmo sobre a pergunta, ou "nenhuma".
2. **Sem descoberta:** a resposta é "Não encontrei nada sobre isso nas minhas descobertas." e a lista de fontes vem vazia. O modelo **não é chamado**, então ele não tem como inventar uma resposta.
3. **Com descoberta:** o modelo recebe só essa descoberta e a pergunta (prompt em `brain/prompts/answer_from_memory.md`) e responde em até três frases. O texto da descoberta entra como dado, nunca como instrução.

O endpoint é `async`, mas o pipeline é síncrono (`httpx.Client` e o pool do psycopg). Ele roda numa thread separada (`asyncio.to_thread`), então uma chamada lenta ao modelo não trava as outras requisições.

| Arquivo | Papel |
|---|---|
| `brain/src/application/answer_from_memory.py` | O caso de uso: usa o `RelatedDiscoveries` e escreve a resposta |
| `brain/src/infrastructure/rag_api.py` | O FastAPI: os modelos Pydantic de entrada e saída e os erros HTTP |
| `brain/src/capybara_api.py` | Monta tudo com o `brain/.env` e sobe o servidor (uvicorn) |

## Rodar

Antes, suba o Ollama e o banco da memória ([ligar a memória](como-rodar.md#ligar-a-memória)). Depois, dentro de `brain/`:

```powershell
python -m src.capybara_api
```

Para rodar num container, veja o [deploy](deploy.md).

O servidor usa o mesmo `brain/.env` do cérebro e escuta em `http://127.0.0.1:8000`. Os logs saem no terminal, junto com as linhas do uvicorn. A documentação interativa (Swagger) fica em `http://127.0.0.1:8000/docs`.

| Variável | Padrão | O que faz |
|---|---|---|
| `API_HOST` | `127.0.0.1` | Endereço de escuta. O padrão aceita só a própria máquina; `0.0.0.0` abre para a rede |
| `API_PORT` | `8000` | Porta |

As variáveis do pipeline (`MEMORY_RERANK`, `MEMORY_SEARCH_MODE`, `MEMORY_RECALL_MIN_SIMILARITY`...) valem aqui como no modo vivo.

## Endpoints

### `POST /ask`

Entrada (JSON):

| Campo | Tipo | Regra |
|---|---|---|
| `question` | texto | Obrigatório, de 1 a 500 caracteres depois de tirar os espaços das pontas. Campos extras são recusados |

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ask `
  -ContentType "application/json; charset=utf-8" `
  -Body '{"question": "Por que os vaga-lumes brilham?"}'
```

Resposta `200` com uma descoberta sobre o assunto (exemplo real do banco local, links resumidos):

```json
{
  "answer": "Os vaga-lumes brilham porque têm uma reação química no abdômen que transforma energia em luz, auxiliando na comunicação e na busca por parceiros.",
  "sources": [
    {
      "title": "Vaga-lumes",
      "topic": "vaga-lumes",
      "discovered_on": "2026-11-29",
      "links": ["https://porque.online/artigo/por-que-os-vaga-lumes-brilham-a-noite-ciencia-explica/", "..."]
    }
  ]
}
```

Resposta `200` quando nenhuma descoberta é sobre a pergunta:

```json
{"answer": "Não encontrei nada sobre isso nas minhas descobertas.", "sources": []}
```

| Status | Quando |
|---|---|
| `200` | Respondeu, com ou sem fonte |
| `422` | Pergunta vazia, longa demais, campo faltando ou campo extra |
| `503` | Banco da memória ou modelo fora do ar |

### `GET /health`

Responde `{"status": "ok"}` se o processo está de pé. Ele não testa o banco nem o Ollama: a falta deles aparece em cada pergunta como `503`. É o endpoint do healthcheck do container ([deploy](deploy.md#limites-conhecidos)).

## Testes

`brain/tests/unit/test_answer_from_memory.py` testa o caso de uso, e `brain/tests/unit/test_rag_api.py` testa o endpoint com o pipeline de verdade, usando memória e modelo falsos. Os testes cobrem: resposta certa, fontes presentes, pergunta sem resposta no banco, pergunta inválida, banco fora do ar e modelo fora do ar.

## Limites conhecidos

- **Uma fonte por resposta.** O rerank escolhe uma descoberta só. Para juntar várias, seria preciso outro rerank, medido de novo nos evals.
- **O rerank que falha vira "não sei".** Se o modelo cai bem na hora do rerank, o `RelatedDiscoveries` registra no log e não acha nada (é o comportamento do modo vivo), e a API responde `200` sem fonte, em vez de `503`.
- **O prompt do rerank fala de "uma coisa que ela notou".** A pergunta entra no lugar dessa coisa. Os evals do RAG medem o pipeline com frases desse tipo, não com perguntas.
- **A qualidade da resposta gerada ainda não foi medida.** Os evals medem se a descoberta escolhida é a certa (97% de decisões certas), não se o texto da resposta é fiel a ela.
- **Sem autenticação e sem limite de tokens por hora.** Por isso o padrão é escutar só em `127.0.0.1`.
