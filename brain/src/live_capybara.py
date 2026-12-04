"""Autonomous mode: the capybara lives on her own and her body follows in the Godot world."""

import logging
from collections.abc import Callable
from dataclasses import asdict

import httpx

from src.application.attention_inbox import AttentionInbox
from src.application.autonomous_loop import AutonomousLoop
from src.application.conversation import Conversation
from src.application.diary_keeper import DiaryKeeper
from src.application.emergency_inbox import EmergencyInbox
from src.application.emergency_voice import EmergencyVoice
from src.application.feelings_voice import FeelingsVoice
from src.application.heart import Heart
from src.application.inner_voice import InnerVoice
from src.application.langgraph_flow import CONVERSATIONS
from src.application.memory_query_expander import MemoryQueryExpander
from src.application.metered_language_model import MeteredLanguageModel
from src.application.night_owl import NightOwl
from src.application.post_writer import PostWriter
from src.application.rain_shelter import RainShelter
from src.application.reels_post_publisher import ReelsPostPublisher
from src.application.reflect_on_discoveries import ReflectOnDiscoveries
from src.application.related_discoveries import RelatedDiscoveries
from src.application.related_memory_chooser import RelatedMemoryChooser
from src.application.rest_keeper import HomeboundBody, HomeboundResourceUser, RestKeeper
from src.application.self_care import SelfCare
from src.application.token_budget import HourlyTokenBudget
from src.application.tools.report_problem_tool import ReportProblemTool
from src.application.voice_mode_switch import VoiceModeSwitch
from src.application.world_now import WorldNow
from src.capybara_chat import (
    build_world_creator_chat,
    creator_presence,
    listen_to_creator,
    listen_to_creator_voice,
    load_world_ears,
    load_world_voice,
    start_creator_conversation,
)
from src.capybara_diary import build_diary_keeper
from src.capybara_heart import build_heart
from src.capybara_letters import CapybaraLetters, build_letters
from src.capybara_reflection import build_reflection
from src.capybara_sky import build_world_sky, describe_sky
from src.capybara_tools import (
    TOOL_RESULT_REMINDER_OVERRIDES,
    build_capybara_tools,
    build_problem_solver,
)
from src.domain.attention import Attention
from src.domain.body import Body
from src.domain.discovery_memory import DiscoveryMemory
from src.domain.emergency import Emergencies
from src.domain.feelings.appraisal import EmotionalEvent, EventKind
from src.domain.feelings.behavior import cycle_pace
from src.domain.language_model import StructuredLanguageModel
from src.domain.rest import Rest
from src.infrastructure.instagram_reels_publisher import InstagramReelsPublisher
from src.infrastructure.jsonl_search_log import SEARCH_LOG_RELATIVE_PATH, JsonlSearchLog
from src.infrastructure.latest_world_inventory import LatestWorldInventory
from src.infrastructure.logging_setup import configure_logging
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.markdown_suggestion_repository import MarkdownSuggestionRepository
from src.infrastructure.model_warm_up import warm_up_in_background
from src.infrastructure.ollama_language_model import OllamaLanguageModel
from src.infrastructure.prompt_loader import load_prompt
from src.infrastructure.saved_files_reader import SavedFilesReader
from src.infrastructure.serial_worker import SerialWorker
from src.infrastructure.settings import Settings
from src.infrastructure.sky_broadcaster import SkyBroadcaster
from src.infrastructure.telemetry import tracing_to_langfuse
from src.infrastructure.traced_language_model import TracedLanguageModel
from src.infrastructure.websocket_body import WebSocketBody
from src.infrastructure.websocket_conversation_display import WebSocketConversationDisplay
from src.infrastructure.world_event_router import WorldEventRouter
from src.infrastructure.world_messages import AwakeMessage, NoticedMessage
from src.infrastructure.world_request_handler import WorldRequestHandler
from src.infrastructure.world_server import WorldServer
from src.long_term_memory import open_long_term_memory

SYSTEM_PROMPT_NAME = "capybara"
TOOL_RESULT_REMINDER_NAME = "tool_result_reminder"
WORLD_NOW_NAME = "world_now"
EMERGENCY_TEMPLATE_NAME = "emergency"
INNER_VOICE_NAME = "autonomous_cycle"
MEMORY_TEMPLATE_NAME = "known_discoveries"
NOTICED_TEMPLATE_NAME = "noticed_things"
RELATED_TEMPLATE_NAME = "related_discoveries"
SUGGESTIONS_TEMPLATE_NAME = "known_suggestions"
EXPAND_MEMORY_QUERY_NAME = "expand_memory_query"
CHOOSE_RELATED_MEMORY_NAME = "choose_related_memory"
FEELINGS_TEMPLATE_NAME = "feelings"
REELS_POST_NAME = "reels_post"
# Each message corrects the sun in the world, which moves it on its own in between.
SKY_PUBLISH_INTERVAL_SECONDS = 10.0
SECONDS_PER_MINUTE = 60.0
REST_ANNOUNCEMENTS = {
    Rest.AWAKE: "A capivara saiu da casinha para viver o dia.",
    Rest.NIGHT_OWL: "A capivara está sem sono: ficou acordada de noite (os ciclos continuam).",
    Rest.SLEEPING: "Anoiteceu: a capivara foi dormir na casinha (os ciclos pausam até amanhecer).",
    Rest.SHELTERING: "Está chovendo: a capivara ficou na casinha, pensativa.",
    Rest.AT_WINDOW: "Está chovendo: a capivara está na janela da casinha, vendo a chuva.",
    Rest.IN_GAZEBO: "Está chovendo: a capivara foi para o coreto ver a chuva.",
}

logger = logging.getLogger(__name__)


def print_thought(thought: str) -> None:
    print(f"Capivara (pensando): {thought}\n", flush=True)


def attention_listener(
    inbox: AttentionInbox, heart: Heart | None = None
) -> Callable[[NoticedMessage], None]:
    """Turns what the world reports into points of attention for her next cycles.

    With a heart, every new thing also sparks a little curiosity and surprise.
    """

    def notice(event: NoticedMessage) -> None:
        if inbox.notice(event.thing, event.description):
            logger.info("New point of attention: %s (%s)", event.thing, event.description)
            if heart is not None:
                heart.feel(EmotionalEvent(EventKind.NOTICED_SOMETHING))
        else:
            logger.debug("Already waiting or resting: %s", event.thing)

    return notice


def build_attention_inbox(settings: Settings) -> AttentionInbox:
    return AttentionInbox(
        Attention(
            settings.attention_capacity,
            rest_seconds=settings.attention_rest_minutes * SECONDS_PER_MINUTE,
        )
    )


def listen_to_emergencies(world_events: WorldEventRouter, inbox: EmergencyInbox) -> None:
    """Emergencies reported by the world land in the inbox, for the loop to read."""

    def on_started(kind: str, description: str) -> None:
        inbox.start(kind, description)

    def on_ended(kind: str, lost: int, at_stake: int) -> None:
        inbox.end(kind)

    world_events.when_emergency_started(on_started)
    world_events.when_emergency_ended(on_ended)


def announce_awake(world_server: WorldServer) -> Callable[[], None]:
    """Tells the world she woke up, so she leaves her house. Remembered for later worlds."""

    def announce() -> None:
        world_server.broadcast(AwakeMessage(), remember=True)

    return announce


def build_language_model(
    settings: Settings,
    http_client: httpx.Client,
    budget: HourlyTokenBudget,
    on_awake: Callable[[], None],
) -> MeteredLanguageModel:
    """The local model, with every call traced (when tracing is on) and counted against
    the hourly token budget. It starts loading in the background right away, so the first
    reply does not wait for the disk, and on_awake runs when that loading ends."""
    ollama_model = OllamaLanguageModel(
        client=http_client,
        model=settings.ollama_model,
        generation_options=settings.ollama_generation_options(),
        keep_alive=settings.ollama_keep_alive,
    )
    warm_up_in_background(ollama_model, on_finished=on_awake)
    traced_model = TracedLanguageModel(
        ollama_model,
        model_name=settings.ollama_model,
        provider_name="ollama",
        model_parameters=asdict(settings.ollama_generation_options()),
    )
    return MeteredLanguageModel(traced_model, budget)


def build_related_discoveries(
    settings: Settings, memory: DiscoveryMemory, language_model: StructuredLanguageModel
) -> RelatedDiscoveries:
    """The RAG pipeline of the inner voice, each step switched on in brain/.env."""
    expander = (
        MemoryQueryExpander(language_model, load_prompt(EXPAND_MEMORY_QUERY_NAME))
        if settings.memory_query_rewriting
        else None
    )
    chooser = (
        RelatedMemoryChooser(language_model, load_prompt(CHOOSE_RELATED_MEMORY_NAME))
        if settings.memory_rerank
        else None
    )
    return RelatedDiscoveries(
        memory, settings.memory_recall_min_similarity, chooser=chooser, expander=expander
    )


def build_inner_voice(
    settings: Settings,
    attention_inbox: AttentionInbox,
    related: RelatedDiscoveries,
    heart: Heart | None = None,
    replies: Callable[[], str] | None = None,
    world_now: Callable[[], str] | None = None,
    emergencies: Callable[[], str] | None = None,
) -> InnerVoice:
    feelings = (
        FeelingsVoice(
            heart,
            load_prompt(FEELINGS_TEMPLATE_NAME),
            MarkdownSuggestionRepository(settings.discoveries_dir),
        )
        if heart is not None
        else None
    )
    return InnerVoice(
        invitation=load_prompt(INNER_VOICE_NAME),
        catalog=MarkdownDiscoveryRepository(settings.discoveries_dir),
        memory_template=load_prompt(MEMORY_TEMPLATE_NAME),
        max_remembered_discoveries=settings.max_remembered_discoveries,
        attention=attention_inbox,
        noticed_template=load_prompt(NOTICED_TEMPLATE_NAME),
        related=related,
        related_template=load_prompt(RELATED_TEMPLATE_NAME),
        suggestions=MarkdownSuggestionRepository(settings.discoveries_dir),
        suggestions_template=load_prompt(SUGGESTIONS_TEMPLATE_NAME),
        feelings=feelings.compose if feelings is not None else None,
        replies=replies,
        world_now=world_now,
        emergencies=emergencies,
    )


def _do_nothing() -> None:
    pass


def _steady_pace() -> float:
    return 1.0


def feeling_hooks(
    heart: Heart | None, body: Body
) -> tuple[Callable[[], None], Callable[[], float]]:
    """What runs before each cycle (taking care of herself) and the pace between cycles
    (slower when she is down, faster in a good tide). Without a heart, neither changes."""
    if heart is None:
        return _do_nothing, _steady_pace
    return SelfCare(heart, body).take_care, lambda: cycle_pace(heart.check_in().emotions)


def before_each_cycle(
    self_care: Callable[[], None], letters: CapybaraLetters | None
) -> Callable[[], None]:
    """First she takes care of herself, then she reads his replies and may write to him."""
    if letters is None:
        return self_care

    def take_care_then_write() -> None:
        self_care()
        letters.before_cycle()

    return take_care_then_write


def after_each_cycle(
    inner_voice: InnerVoice,
    letters: CapybaraLetters | None,
    reflection: ReflectOnDiscoveries | None,
) -> Callable[[], None]:
    """After a cycle that finished: she lets go of what she noticed and of the replies she
    read, then, when enough new discoveries piled up, reflects on them."""

    def release_and_reflect() -> None:
        inner_voice.release_offered()
        if letters is not None:
            letters.after_cycle()
        if reflection is not None:
            reflection.reflect_without_stopping()

    return release_and_reflect


def think_aloud_and_write(diary_keeper: DiaryKeeper) -> Callable[[str], None]:
    """Each thought of a cycle is printed in the terminal and kept in her diary."""

    def print_and_keep(thought: str) -> None:
        print_thought(thought)
        diary_keeper.keep(thought)

    return print_and_keep


def build_night_owl(settings: Settings) -> NightOwl:
    return NightOwl(
        settings.night_owl_chance,
        woken_seconds=settings.night_owl_woken_minutes * SECONDS_PER_MINUTE,
    )


def waking_her_up(
    wake_up: Callable[[], None], on_creator_said: Callable[[str], None]
) -> Callable[[str], None]:
    """A typed message from her creator wakes her up before she listens to it."""

    def wake_up_and_listen(text: str) -> None:
        wake_up()
        on_creator_said(text)

    return wake_up_and_listen


def waking_her_up_by_voice(
    wake_up: Callable[[], None], on_creator_talking: Callable[[bool], None]
) -> Callable[[bool], None]:
    """Her creator starting to talk out loud wakes her up before she listens."""

    def wake_up_and_listen(talking: bool) -> None:
        if talking:
            wake_up()
        on_creator_talking(talking)

    return wake_up_and_listen


def show_and_announce_rest(body: WebSocketBody) -> Callable[[Rest], None]:
    """Each change of her rest goes to the world and is told in the terminal."""

    def show_and_announce(rest: Rest) -> None:
        body.show_rest(rest)
        print(REST_ANNOUNCEMENTS[rest] + "\n", flush=True)

    return show_and_announce


def build_saved_things_answerer(settings: Settings) -> WorldRequestHandler:
    """Lets the world show her notes, drawings and searches without reading the disk, and
    publish the Reels posts her creator approved (when Instagram is configured)."""
    handler = WorldRequestHandler(
        SavedFilesReader(settings.discoveries_dir),
        JsonlSearchLog(settings.discoveries_dir / SEARCH_LOG_RELATIVE_PATH),
    )
    if settings.instagram_configured():
        instagram = InstagramReelsPublisher(
            settings.instagram_user_id,
            settings.instagram_access_token,
            settings.instagram_api_version,
        )
        handler.publish_posts_with(
            ReelsPostPublisher(settings.clips_dir, instagram, settings.instagram_mark_ai_generated),
            instagram.network_name,
        )
    return handler


def main() -> None:
    settings = Settings()
    configure_logging(settings.log_file, settings.log_level)
    budget = HourlyTokenBudget(settings.max_tokens_per_hour)
    attention_inbox = build_attention_inbox(settings)
    system_prompt = load_prompt(SYSTEM_PROMPT_NAME)
    tool_result_reminder = load_prompt(TOOL_RESULT_REMINDER_NAME)
    heart = build_heart(settings)
    world_events = WorldEventRouter(on_noticed=attention_listener(attention_inbox, heart))
    emergency_inbox = EmergencyInbox(
        Emergencies(), urgent_interval_seconds=settings.emergency_cycle_interval_seconds
    )
    listen_to_emergencies(world_events, emergency_inbox)
    # Registered before the server opens: the world sends its voice mode as soon as it connects.
    voice_mode = VoiceModeSwitch()
    world_events.when_voice_mode_changed(voice_mode.switch_to)
    # Same reason: the world sends what she can use in it as soon as it connects.
    world_inventory = LatestWorldInventory()
    world_events.when_inventory_received(world_inventory.update)
    world_requests = build_saved_things_answerer(settings)
    with (
        tracing_to_langfuse(settings),
        WorldServer(
            settings.world_server_host,
            settings.world_server_port,
            on_event=world_events.route,
            on_request=world_requests.handle,
        ) as world_server,
        httpx.Client(
            base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds
        ) as http_client,
        open_long_term_memory(settings, http_client) as memory,
        httpx.Client(timeout=settings.weather_timeout_seconds) as weather_client,
    ):
        body = WebSocketBody(world_server)
        if heart is not None:
            heart.watch(body.show_feelings)
            body.show_feelings(heart.check_in())
        rest_keeper = RestKeeper(
            on_change=show_and_announce_rest(body),
            night_owl=build_night_owl(settings),
            rain_shelter=RainShelter(),
        )
        # Her tools, letters and self-care move this body: it stays home while she rests.
        home_body = HomeboundBody(body, rest_keeper.now)
        diary_keeper = build_diary_keeper(settings, world_server, heart)
        problem_solver = build_problem_solver(
            settings,
            http_client,
            world_inventory,
            HomeboundResourceUser(body, rest_keeper.now),
            diary_keeper,
        )
        language_model = build_language_model(
            settings, http_client, budget, on_awake=announce_awake(world_server)
        )
        world_requests.suggest_posts_with(
            PostWriter(language_model, system_prompt, load_prompt(REELS_POST_NAME))
        )
        world_sky = build_world_sky(settings, weather_client)
        world_now = WorldNow(
            world_sky.look, load_prompt(WORLD_NOW_NAME), rest=rest_keeper.now
        ).compose
        letters = build_letters(
            settings, heart, world_server, world_events, language_model, system_prompt, home_body
        )
        inner_voice = build_inner_voice(
            settings,
            attention_inbox,
            build_related_discoveries(settings, memory, language_model),
            heart,
            replies=letters.reply_reader.compose if letters is not None else None,
            world_now=world_now,
            emergencies=EmergencyVoice(
                emergency_inbox, load_prompt(EMERGENCY_TEMPLATE_NAME)
            ).compose,
        )

        presence = creator_presence(settings)
        ears = load_world_ears(settings)
        creator_chat = build_world_creator_chat(
            start_creator_conversation(settings, language_model, http_client, memory, heart),
            presence,
            world_server,
            heart,
            voice=load_world_voice(settings),
            voice_mode=voice_mode,
            world_now=world_now,
        )

        def start_conversation() -> Conversation:
            return CONVERSATIONS[settings.multi_agent_orchestrator](
                language_model,
                system_prompt,
                tools=build_capybara_tools(
                    settings,
                    language_model,
                    http_client,
                    home_body,
                    memory,
                    heart,
                    report_problem=lambda: ReportProblemTool(problem_solver, world_inventory),
                ),
                max_steps=settings.max_tool_steps,
                tool_result_reminder=tool_result_reminder,
                tool_result_reminders=TOOL_RESULT_REMINDER_OVERRIDES,
                before_step=presence.wait_while_talking,
            )

        self_care, pace = feeling_hooks(heart, home_body)
        loop = AutonomousLoop(
            start_conversation,
            budget,
            inner_voice.compose,
            settings.autonomous_cycle_interval_seconds,
            on_thought=think_aloud_and_write(diary_keeper),
            on_cycle_finished=after_each_cycle(
                inner_voice, letters, build_reflection(settings, memory, language_model)
            ),
            before_cycle=before_each_cycle(self_care, letters),
            pace=pace,
            wait_for_turn=presence.wait_while_talking,
            is_asleep=rest_keeper.is_asleep,
            sleep=emergency_inbox.wait,
        )
        print(
            f"A capivara está viva. Abra o mundo no Godot (ws://{settings.world_server_host}:"
            f"{settings.world_server_port}). Ctrl+C para encerrar.\n"
        )
        print(describe_sky(settings, world_sky.look()) + "\n")
        with (
            SkyBroadcaster(
                world_sky,
                world_server,
                SKY_PUBLISH_INTERVAL_SECONDS,
                on_published=rest_keeper.update,
            ),
            SerialWorker("creator-chat") as chat_worker,
        ):
            world_events.when_creator_said(
                waking_her_up(rest_keeper.wake_up, listen_to_creator(creator_chat, chat_worker))
            )
            world_events.when_conversation_ended(creator_chat.end_conversation)
            if ears is not None:
                world_events.when_creator_talking(
                    waking_her_up_by_voice(
                        rest_keeper.wake_up,
                        listen_to_creator_voice(
                            creator_chat,
                            chat_worker,
                            ears,
                            WebSocketConversationDisplay(world_server),
                        ),
                    )
                )
            try:
                loop.run()
            except KeyboardInterrupt:
                print("A capivara foi dormir.")


if __name__ == "__main__":
    main()
