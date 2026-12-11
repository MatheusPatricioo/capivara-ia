"""The multi-agent flow rebuilt in LangGraph, as an alternative orchestrator.

The roles, prompts, tools and checks are the same as in the native flow (Conversation and
SaveDiscoveryTool): only who decides the next step changes, from Python loops and ifs to
the edges of a graph. MULTI_AGENT_ORCHESTRATOR in brain/.env (or --orquestrador in the
evals) picks one; docs/multiagente-langgraph.md compares them.

    researcher ──tool calls──> tools ──(steps left)──> researcher ──(no tool call)──> END
    save_discovery: prepare ──> reviewer ──(approved)──> save ──> artist ──> END
                                         └─(rejected)──> END (the message goes back to her)
"""

import logging
from functools import cached_property
from typing import Literal, NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.application.conversation import Conversation, StepLimitReachedError
from src.application.tools.save_discovery_tool import SaveDiscoveryTool
from src.domain.discovery import Discovery
from src.domain.language_model import ChatMessage, Role
from src.domain.tool import ToolError

Orchestrator = Literal["native", "langgraph"]

RESEARCHER = "researcher"
TOOLS = "tools"
PREPARE = "prepare"
REVIEWER = "reviewer"
SAVE = "save"
ARTIST = "artist"
# Each research step runs two nodes (researcher, tools); the step limit ends the graph first.
NODES_PER_STEP = 2

logger = logging.getLogger(__name__)


class TurnState(TypedDict):
    messages: list[ChatMessage]
    """This turn's messages: her question, the replies and the tool results."""
    step: int


class GraphConversation(Conversation):
    """The researcher of Conversation, with her turn as a graph of two nodes: she thinks
    (researcher) and her tools run (tools), until she answers or runs out of steps.

    Tool runs, reminders, tracing and before_step are Conversation's own: only the loop
    is the graph's.
    """

    def _answer(self, user_message: str) -> tuple[str, int]:
        start: TurnState = {"messages": [ChatMessage(Role.USER, user_message)], "step": 0}
        final = self._turn_graph.invoke(
            start, {"recursion_limit": NODES_PER_STEP * self._max_steps + NODES_PER_STEP}
        )
        messages, step_count = final["messages"], final["step"]
        if messages[-1].role == Role.TOOL:
            logger.warning("Step limit of %d reached without an answer", self._max_steps)
            raise StepLimitReachedError(f"The model did not answer within {self._max_steps} steps")
        self._history.extend(messages)
        logger.info("Answered in %d step(s)", step_count)
        return messages[-1].content, step_count

    @cached_property
    def _turn_graph(self) -> CompiledStateGraph[TurnState, None, TurnState, TurnState]:
        graph = StateGraph(TurnState)
        graph.add_node(RESEARCHER, self._researcher)
        graph.add_node(TOOLS, self._tools)
        graph.add_edge(START, RESEARCHER)
        graph.add_conditional_edges(RESEARCHER, _after_researcher, [TOOLS, END])
        graph.add_conditional_edges(TOOLS, self._after_tools, [RESEARCHER, END])
        return graph.compile()

    def _researcher(self, state: TurnState) -> TurnState:
        self._before_step()
        tool_definitions = [tool.definition for tool in self._tools_by_name.values()]
        reply = self._language_model.chat([*self._history, *state["messages"]], tool_definitions)
        return {"messages": [*state["messages"], reply], "step": state["step"] + 1}

    def _tools(self, state: TurnState) -> TurnState:
        request = state["messages"][-1]
        results = [self._run_tool(tool_call, state["step"]) for tool_call in request.tool_calls]
        return {"messages": [*state["messages"], *results], "step": state["step"]}

    def _after_tools(self, state: TurnState) -> str:
        """Like the native loop, the tools of the last step still run before it gives up."""
        return RESEARCHER if state["step"] < self._max_steps else END


def _after_researcher(state: TurnState) -> str:
    return TOOLS if state["messages"][-1].tool_calls else END


class SaveState(TypedDict):
    arguments: dict[str, object]
    discovery: NotRequired[Discovery]
    rejection: NotRequired[str]
    """What the reviewer told her, when she barred the discovery."""
    file_name: NotRequired[str]
    result: NotRequired[str]


class GraphSaveDiscoveryTool(SaveDiscoveryTool):
    """save_discovery with the team as a graph: prepare (her hand-in, checked), reviewer,
    save and artist. A rejection ends the graph, and its message goes back to the
    researcher as a tool error, as in the native tool.

    Each node calls the native tool's own step, so the checks and messages are the same.
    """

    def run(self, arguments: dict[str, object]) -> str:
        final = self._save_graph.invoke({"arguments": arguments})
        if "rejection" in final:
            raise ToolError(final["rejection"])
        return str(final["result"])

    @cached_property
    def _save_graph(self) -> CompiledStateGraph[SaveState, None, SaveState, SaveState]:
        graph = StateGraph(SaveState)
        graph.add_node(PREPARE, self._prepare)
        graph.add_node(REVIEWER, self._reviewer)
        graph.add_node(SAVE, self._save)
        graph.add_node(ARTIST, self._artist)
        graph.add_edge(START, PREPARE)
        graph.add_edge(PREPARE, REVIEWER)
        graph.add_conditional_edges(REVIEWER, _after_review, [SAVE, END])
        graph.add_edge(SAVE, ARTIST)
        graph.add_edge(ARTIST, END)
        return graph.compile()

    def _prepare(self, state: SaveState) -> SaveState:
        """Invalid fields or sources she did not search raise ToolError, before any review."""
        return {**state, "discovery": self._discovery_from(state["arguments"])}

    def _reviewer(self, state: SaveState) -> SaveState:
        try:
            self._review(state["discovery"])
        except ToolError as rejection:
            return {**state, "rejection": str(rejection)}
        return state

    def _save(self, state: SaveState) -> SaveState:
        return {**state, "file_name": self._store(state["discovery"])}

    def _artist(self, state: SaveState) -> SaveState:
        saved_drawing = self._sketch(state["discovery"])
        result = self._with_follow_up(self._result_message(state["file_name"], saved_drawing))
        return {**state, "result": result}


def _after_review(state: SaveState) -> str:
    return END if "rejection" in state else SAVE


CONVERSATIONS: dict[Orchestrator, type[Conversation]] = {
    "native": Conversation,
    "langgraph": GraphConversation,
}
SAVE_DISCOVERY_TOOLS: dict[Orchestrator, type[SaveDiscoveryTool]] = {
    "native": SaveDiscoveryTool,
    "langgraph": GraphSaveDiscoveryTool,
}
