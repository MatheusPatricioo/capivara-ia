"""The MCP server through a real MCP client, connected in memory (no process, no network)."""

import pytest
from mcp.client import Client
from mcp.types import TextContent

from src.application.capybara_library import CapybaraLibrary, LibraryShelves
from src.infrastructure.mcp_server import build_mcp_server
from tests.fakes.in_memory_diary import InMemoryDiary
from tests.fakes.in_memory_mailbox import InMemoryMailbox
from tests.fakes.library_shelves import CannedWebSearcher, InMemoryDiscoveryArchive, a_discovery

pytestmark = pytest.mark.anyio

EXPECTED_TOOLS = {
    "list_discoveries",
    "read_discovery",
    "search_memory",
    "search_web",
    "read_diary",
    "read_letters",
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def client() -> Client:
    archive = InMemoryDiscoveryArchive({"2026-11-20-lontras.md": a_discovery("Lontras")})
    shelves = LibraryShelves(archive, InMemoryDiary(), InMemoryMailbox(), CannedWebSearcher([]))
    return Client(build_mcp_server(CapybaraLibrary(shelves)))


def text_of(content: object) -> str:
    assert isinstance(content, TextContent)
    return content.text


async def test_offers_her_tools(client: Client) -> None:
    async with client:
        tools = await client.list_tools()

    assert {tool.name for tool in tools.tools} == EXPECTED_TOOLS


async def test_every_tool_only_reads(client: Client) -> None:
    async with client:
        tools = await client.list_tools()

    assert all(tool.annotations and tool.annotations.read_only_hint for tool in tools.tools)


async def test_a_client_reads_a_discovery_through_a_tool(client: Client) -> None:
    async with client:
        result = await client.call_tool("read_discovery", {"file_name": "2026-11-20-lontras.md"})

    assert text_of(result.content[0]).startswith("# Lontras")


async def test_an_unknown_discovery_comes_back_as_an_error_with_the_reason(
    client: Client,
) -> None:
    async with client:
        result = await client.call_tool("read_discovery", {"file_name": "nao-existe.md"})

    assert result.is_error
    assert "nao-existe.md" in text_of(result.content[0])


async def test_a_client_reads_a_discovery_as_a_resource(client: Client) -> None:
    async with client:
        result = await client.read_resource("discovery://2026-11-20-lontras.md")

    assert "# Lontras" in getattr(result.contents[0], "text", "")
