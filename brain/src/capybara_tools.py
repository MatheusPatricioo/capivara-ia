"""Builds the capybara's tools. Shared by the chat and by the autonomous (live) mode."""

import logging
from collections.abc import Callable

import httpx
from ddgs import DDGS

from src.application.category_matcher import CategoryMatcher
from src.application.doodle_category_chooser import DoodleCategoryChooser
from src.application.drawing_artist import DrawingArtist
from src.application.fallback_web_searcher import FallbackWebSearcher
from src.application.illustrate_discovery import IllustrateDiscovery
from src.application.langgraph_flow import SAVE_DISCOVERY_TOOLS
from src.application.llm_source_reviewer import LlmSourceReviewer
from src.application.remembering_discovery_repository import RememberingDiscoveryRepository
from src.application.repeated_suggestions import RepeatedSuggestions
from src.application.review_gate import ReviewGate
from src.application.solve_problem import SolveProblem, ThoughtKeeper
from src.application.tools.conversation_discoveries import ConversationDiscoveries
from src.application.tools.embodied_tool import EmbodiedTool
from src.application.tools.feeling_tool import Feeler, FeelingTool, always, search_feeling
from src.application.tools.recall_memory_tool import RecallMemoryTool
from src.application.tools.seen_sources import SeenSources
from src.application.tools.suggest_improvement_tool import SuggestImprovementTool
from src.application.tools.web_search_tool import WebSearchTool
from src.domain.body import Body, Place
from src.domain.capybara_hand import CapybaraHand
from src.domain.discovery import DiscoveryRepository
from src.domain.discovery_memory import DiscoveryMemory
from src.domain.feelings.appraisal import EventKind
from src.domain.language_model import StructuredLanguageModel
from src.domain.problem_solving import ResourceUser, WorldInventory
from src.domain.tool import Tool
from src.domain.web_search import WebSearcher
from src.infrastructure.duckduckgo_web_searcher import DuckDuckGoWebSearcher
from src.infrastructure.json_embedding_cache import JsonEmbeddingCache
from src.infrastructure.json_search_history import JsonSearchHistory
from src.infrastructure.jsonl_search_log import SEARCH_LOG_RELATIVE_PATH, JsonlSearchLog
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.markdown_suggestion_repository import MarkdownSuggestionRepository
from src.infrastructure.ollama_text_embedder import OllamaTextEmbedder
from src.infrastructure.png_drawing_repository import PngDrawingRepository
from src.infrastructure.prompt_loader import load_prompt
from src.infrastructure.quickdraw_doodles import (
    DEFAULT_EMBEDDING_CACHE_FILE,
    load_category_labels,
    load_doodle_library,
)
from src.infrastructure.settings import Settings
from src.infrastructure.wikipedia_web_searcher import WikipediaWebSearcher

logger = logging.getLogger(__name__)

SEARCH_HISTORY_FILE_NAME = "search-history.json"
# Tools whose results skip the general reminder. After save_discovery, the reminder ("call
# save_discovery now... then tell your creator") buried what had just happened and made her narrate
# instead of acting. Measured on real moments after a save: 11/20 drawings with it, 16/20 without.
# web_search adds the reminder itself, only after real results (WEB_SEARCH_FOLLOW_UP_PROMPT_NAME):
# after a refused or empty search, "tell your creator what you found" made her answer as if
# someone had spoken to her.
TOOL_RESULT_REMINDER_OVERRIDES = {"save_discovery": "", "web_search": ""}
WEB_SEARCH_FOLLOW_UP_PROMPT_NAME = "tool_result_reminder"
CHOOSE_DOODLE_PROMPT_NAME = "choose_doodle"
# Added to every successful save: the moment a discovery can turn into a wish for her world.
# Measured on real moments right after a save: 0/20 suggestions with the rule only in the
# system prompt, about 1 in 10 with this invitation (all concrete and in the right moments).
SUGGESTION_INVITATION_PROMPT_NAME = "suggestion_invitation"
SOURCE_REVIEWER_PROMPT_NAME = "source_reviewer"


def build_capybara_tools(
    settings: Settings,
    language_model: StructuredLanguageModel,
    http_client: httpx.Client,
    body: Body | None = None,
    memory: DiscoveryMemory | None = None,
    heart: Feeler | None = None,
    report_problem: Callable[[], Tool] | None = None,
) -> list[Tool]:
    """Creates fresh tools for one conversation. With a body, each tool walks to its place.

    With report_problem (it builds a fresh ReportProblemTool), she can tell about a problem
    and solve it with her world. That tool is not walked to the computer: solving the
    problem decides where she goes.

    The doodle for a discovery is chosen with retrieve and rerank: http_client reaches
    Ollama's embedding model (retrieve) and language_model picks among them (rerank).

    With a memory, every saved discovery is also remembered for later cycles, and she can
    search her treasure with recall_memory (agentic RAG).

    After saving a discovery, she may suggest one thing for her world (suggest_improvement),
    inspired by the discovery she just saved in this same conversation.

    With a heart, she feels what comes out of her tools: a search that found something,
    one that found nothing, a saved discovery, a wish made.

    There is no draw tool: every saved discovery is offered a drawing automatically, because
    with a draw tool she often said she would draw and never called it.
    """
    seen_sources = SeenSources()
    saved_discoveries = ConversationDiscoveries()
    web_search_tool = WebSearchTool(
        build_web_searcher(settings, http_client),
        seen_sources=seen_sources,
        search_history=JsonSearchHistory(settings.discoveries_dir / SEARCH_HISTORY_FILE_NAME),
        search_log=JsonlSearchLog(settings.discoveries_dir / SEARCH_LOG_RELATIVE_PATH),
        follow_up=load_prompt(WEB_SEARCH_FOLLOW_UP_PROMPT_NAME),
    )
    illustrator = _build_illustrator(settings, language_model, http_client)
    save_discovery_tool = SAVE_DISCOVERY_TOOLS[settings.multi_agent_orchestrator](
        _build_discovery_repository(settings, memory),
        seen_sources,
        illustrate=illustrator.illustrate,
        saved_discoveries=saved_discoveries,
        follow_up=load_prompt(SUGGESTION_INVITATION_PROMPT_NAME),
        review_gate=build_review_gate(settings, language_model),
    )
    suggest_improvement_tool = _build_suggest_improvement_tool(
        settings, http_client, saved_discoveries
    )
    tools: list[Tool] = [web_search_tool, save_discovery_tool, suggest_improvement_tool]
    if heart is not None:
        tools = [
            FeelingTool(web_search_tool, heart, search_feeling, EventKind.SEARCH_FAILED),
            FeelingTool(save_discovery_tool, heart, always(EventKind.DISCOVERY_SAVED)),
            FeelingTool(suggest_improvement_tool, heart, always(EventKind.WISH_MADE)),
        ]
    if memory is not None and settings.memory_recall_tool:
        # Agentic RAG: she decides when to look into her treasure, like a web search.
        tools.append(RecallMemoryTool(memory, settings.memory_recall_min_similarity))
    if body is not None:
        # Searching, saving and remembering all happen at the computer, where her files live.
        tools = [EmbodiedTool(tool, body, Place.COMPUTER) for tool in tools]
    if report_problem is not None:
        tools.append(report_problem())
    return tools


def build_problem_solver(
    settings: Settings,
    http_client: httpx.Client,
    inventory: WorldInventory,
    resource_user: ResourceUser,
    thought_keeper: ThoughtKeeper,
) -> SolveProblem:
    """Uses what her world has, or writes the problem in her diary and asks for it."""
    suggestions = MarkdownSuggestionRepository(settings.discoveries_dir)
    return SolveProblem(
        inventory,
        resource_user,
        thought_keeper,
        suggestions,
        _build_repeated_suggestions(settings, http_client, suggestions),
    )


def _build_repeated_suggestions(
    settings: Settings, http_client: httpx.Client, suggestions: MarkdownSuggestionRepository
) -> RepeatedSuggestions:
    return RepeatedSuggestions(
        suggestions,
        OllamaTextEmbedder(http_client, settings.ollama_embedding_model),
        settings.suggestion_repeat_min_similarity,
    )


def _build_suggest_improvement_tool(
    settings: Settings, http_client: httpx.Client, saved_discoveries: ConversationDiscoveries
) -> SuggestImprovementTool:
    suggestions = MarkdownSuggestionRepository(settings.discoveries_dir)
    return SuggestImprovementTool(
        suggestions,
        _build_repeated_suggestions(settings, http_client, suggestions),
        saved_discoveries,
    )


def _build_illustrator(
    settings: Settings, language_model: StructuredLanguageModel, http_client: httpx.Client
) -> IllustrateDiscovery:
    """Draws a doodle for each saved discovery, chosen with retrieve and rerank."""
    return IllustrateDiscovery(
        DoodleCategoryChooser(
            _build_category_matcher(settings, http_client),
            language_model,
            load_prompt(CHOOSE_DOODLE_PROMPT_NAME),
        ),
        load_doodle_library(),
        CapybaraHand(),
        DrawingArtist(PngDrawingRepository(settings.discoveries_dir)),
    )


def build_review_gate(
    settings: Settings, language_model: StructuredLanguageModel
) -> ReviewGate | None:
    """The source reviewer, a second agent on the same local model with its own prompt.

    A fresh gate per conversation: the rounds of rejection count within one conversation.
    """
    if not settings.reviewer_enabled:
        return None
    reviewer = LlmSourceReviewer(language_model, load_prompt(SOURCE_REVIEWER_PROMPT_NAME))
    return ReviewGate(
        reviewer,
        min_supported_share=settings.reviewer_min_supported_share,
        max_rounds=settings.reviewer_max_rounds,
    )


def build_web_searcher(settings: Settings, http_client: httpx.Client) -> WebSearcher:
    """DuckDuckGo (through ddgs) first; Wikipedia when it finds nothing, if a contact is set."""
    main_searcher = DuckDuckGoWebSearcher(
        DDGS(),
        backend=settings.web_search_backend,
        region=settings.web_search_region,
    )
    if not settings.wikipedia_contact:
        logger.warning("WIKIPEDIA_CONTACT is empty: the Wikipedia fallback search is off")
        return main_searcher
    wikipedia_searcher = WikipediaWebSearcher(
        http_client,
        contact=settings.wikipedia_contact,
        language=settings.wikipedia_language,
        timeout_seconds=settings.wikipedia_timeout_seconds,
    )
    return FallbackWebSearcher(main_searcher, wikipedia_searcher)


def _build_discovery_repository(
    settings: Settings, memory: DiscoveryMemory | None
) -> DiscoveryRepository:
    repository = MarkdownDiscoveryRepository(settings.discoveries_dir)
    if memory is None:
        return repository
    return RememberingDiscoveryRepository(repository, memory)


def _build_category_matcher(settings: Settings, http_client: httpx.Client) -> CategoryMatcher:
    model = settings.ollama_embedding_model
    return CategoryMatcher(
        OllamaTextEmbedder(http_client, model),
        load_category_labels(),
        JsonEmbeddingCache(DEFAULT_EMBEDDING_CACHE_FILE, model),
    )
