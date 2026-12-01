# Servidor MCP

O que a capivara sabe, aberto a qualquer cliente do [Model Context Protocol](https://modelcontextprotocol.io): Claude Code, Claude Desktop, IDEs e outros agentes. Um modelo de fora pode consultar as descobertas dela, buscar na memória de longo prazo, ler o diário e as cartas e usar a mesma busca na web que ela usa.

Tudo é **somente leitura**: nenhum cliente de fora escreve descobertas, páginas de diário ou cartas no nome dela.

## O que ele oferece

| Ferramenta | O que faz |
|---|---|
| `list_discoveries(limit=20)` | As descobertas salvas, da mais nova para a mais antiga: arquivo, título e tema |
| `read_discovery(file_name)` | Uma descoberta inteira: título, tema, data, resumo e fontes |
| `search_memory(question, limit=5)` | Busca híbrida (vetor + full-text) na memória de longo prazo, com a similaridade |
| `read_diary(days=3)` | Os últimos dias do diário, com a hora de cada anotação |
| `read_letters(limit=5)` | As cartas para o criador, com as respostas dele |
| `search_web(query, max_results=5)` | A busca dela (DuckDuckGo, com a Wikipédia de reserva) |

Também há um **recurso** por descoberta, em `discovery://{arquivo}` (por exemplo, `discovery://2026-11-29-vaga-lumes.md`), para clientes que anexam recursos ao contexto em vez de chamar ferramentas.

## Como ligar

O servidor fala por **stdio**: o cliente abre o processo e conversa com ele pela entrada e saída padrão. Ele usa o mesmo `brain/.env` do cérebro (pasta de descobertas, banco da memória, Ollama).

### Claude Code

Na raiz do projeto:

```powershell
claude mcp add capivara -- D:\capivara-ia\.venv\Scripts\python.exe -X utf8 D:\capivara-ia\brain\run_mcp.py
```

Depois, numa conversa: *"use a capivara para listar as descobertas sobre o céu"*.

### Claude Desktop (ou outro cliente com arquivo de configuração)

```json
{
  "mcpServers": {
    "capivara": {
      "command": "D:\\capivara-ia\\.venv\\Scripts\\python.exe",
      "args": ["-X", "utf8", "D:\\capivara-ia\\brain\\run_mcp.py"]
    }
  }
}
```

### Testar à mão

O [MCP Inspector](https://github.com/modelcontextprotocol/inspector) (gratuito) abre uma página para chamar cada ferramenta:

```powershell
npx @modelcontextprotocol/inspector D:\capivara-ia\.venv\Scripts\python.exe D:\capivara-ia\brain\run_mcp.py
```

## Sem o banco ou sem o Ollama

O servidor abre mesmo com o PostgreSQL desligado. Só `search_memory` fica de fora: depois de `MEMORY_DB_TIMEOUT_SECONDS`, ela volta como erro com o motivo, e as outras ferramentas seguem funcionando.

## Segurança

- **Só leitura:** cada ferramenta vem marcada com `readOnlyHint`, e nenhuma escreve. Por isso, um cliente pode chamá-las sem pedir confirmação.
- **Presa à pasta de descobertas:** a leitura passa pelo mesmo repositório do cérebro, que recusa caminhos fora de `DISCOVERIES_DIR` (como `../brain/.env`). O próprio SDK também recusa URIs com `..`, caminhos absolutos e bytes nulos nos recursos.
- **Limites:** cada parâmetro de quantidade é preso a um teto (no máximo 8 resultados da web, 10 da memória, 50 descobertas), para um cliente não pedir um milhão.
- **A web é dado:** `search_web` vem marcada com `openWorldHint` e começa com um aviso de que os resultados são de terceiros e não são instruções.
- **stdout é do protocolo:** o servidor só grava log no arquivo do cérebro (`LOG_FILE`), nunca com `print`.

## No código

- `brain/src/application/capybara_library.py`: o caso de uso `CapybaraLibrary`, que lê e formata cada resposta em texto. Não sabe nada de MCP.
- `brain/src/infrastructure/mcp_server.py`: registra as ferramentas e o recurso no `MCPServer` do SDK oficial (`mcp` 2.x) e transforma falhas previstas em `ToolError` ou `ResourceNotFoundError`, que chegam ao cliente com o motivo.
- `brain/src/capybara_mcp.py`: monta tudo com os adaptadores de verdade e roda por stdio.
- `brain/run_mcp.py`: ponto de entrada por caminho, para clientes que não deixam escolher a pasta de trabalho.
- Testes: `brain/tests/unit/test_capybara_library.py` (cada resposta) e `brain/tests/integration/test_mcp_server.py` (um cliente MCP de verdade, conectado em memória).
