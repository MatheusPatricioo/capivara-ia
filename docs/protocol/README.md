# Protocolo mundo ↔ cérebro

O cérebro (Python) e qualquer cliente visual (hoje, o mundo em Godot) conversam por WebSocket, em `ws://127.0.0.1:8765` por padrão, trocando mensagens JSON. Cada mensagem tem um campo `type` que diz qual é.

Os dois arquivos desta pasta são o contrato, em [JSON Schema](https://json-schema.org) (draft 2020-12):

| Arquivo | O que descreve |
|---|---|
| `world-to-brain.schema.json` | O que o cliente pode mandar: **eventos** (avisos sem resposta, como `noticed` e `creator_said`) e **pedidos** (como `list_drawings`). |
| `brain-to-world.schema.json` | O que o cérebro manda: **ordens para o corpo** (como `go_to`, `feelings` e `speech`, para todos os clientes) e **respostas** aos pedidos (só para quem perguntou). |

## Urgências

O cliente avisa quando começa algo urgente no mundo dela (`emergency_started`) e quando acaba (`emergency_ended`). O `kind` identifica a urgência, e só o cérebro decide o que ela faz a respeito. No fim, `lost` diz quantas coisas se perderam e `at_stake`, quantas estavam em risco. Os dois são 0 quando nada podia se perder, e `lost` nunca passa de `at_stake`.

```json
{"type": "emergency_started", "kind": "flower_fire", "description": "o canteiro de flores vermelhas, perto do lago, está pegando fogo"}
{"type": "emergency_ended", "kind": "flower_fire", "lost": 2, "at_stake": 12}
```

## Pedidos e respostas

Um pedido leva um `request_id` escolhido pelo cliente (letras, números, `_` e `-`, até 64 caracteres). O cérebro sempre responde com o mesmo `request_id`: com a resposta esperada ou com `request_failed`, cujo `reason` é `not_found`, `unreadable`, `invalid_request` ou `unavailable` (o pedido precisa do modelo dela, que está desligado ou carregando). As respostas podem chegar fora de ordem: um pedido lento não segura os outros.

```json
{"type": "list_drawings", "request_id": "world-1"}
{"type": "drawing_list", "request_id": "world-1", "folder_path": "D:/capivara-descobertas",
 "drawings": [{"id": "2026-11-23-sol.png", "title": "sol", "saved_at": "2026-11-23T14:30", "done": false}]}

{"type": "get_drawing", "request_id": "world-2", "id": "2026-11-23-sol.png"}
{"type": "drawing", "request_id": "world-2", "id": "2026-11-23-sol.png", "title": "sol", "png_base64": "iVBORw0KGgo..."}
```

O pedido `suggest_post` pede à capivara a legenda e as hashtags de um vídeo do Reels, a partir da narração do criador. Ela escreve com o modelo dela, então pode levar alguns segundos. Nada é publicado por aqui: o criador revisa e edita antes.

```json
{"type": "suggest_post", "request_id": "world-3", "narration": "olha só os vaga-lumes"}
{"type": "post_suggestion", "request_id": "world-3", "caption": "Fui ver os vaga-lumes!", "hashtags": ["#capivara", "#natureza"]}
```

O pedido `publish_post` publica o vídeo legendado de um clipe (o mundo só o manda depois que o criador clica em Postar). Ele leva o nome da pasta do clipe (`clip`, sem caminho) e o texto aprovado, e a resposta é `post_published`, com a `url` do post, ou `publish_failed`, com a `message` em português. O upload pode levar minutos.

O cliente nunca lê a pasta de descobertas. Ele trata o `id` como uma etiqueta opaca, só para pedir o item depois, e mostra o `title`, que já vem pronto do cérebro. O `folder_path` serve apenas para exibir a pasta ou abri-la quando o cérebro roda na mesma máquina.

## Gerar de novo

Os schemas são gerados a partir dos modelos Pydantic em `brain/src/infrastructure/world_messages.py` e `world_requests.py`. Nunca edite os arquivos à mão. Depois de mudar uma mensagem, rode:

```powershell
cd brain
python -m src.export_protocol_schema
```

Um teste (`test_protocol_schema.py`) falha enquanto os arquivos commitados estiverem desatualizados, e outro (`test_protocol_contract.py`) valida com a biblioteca `jsonschema` uma mensagem real de cada tipo contra estes arquivos, nos dois sentidos.
