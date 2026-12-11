"""Runs the evals against the real models and writes a Markdown report.

Needs Ollama (chat and embedding models) and, for the retrieval eval, the PostgreSQL from
compose.yaml. The retrieval eval uses its own database ("<MEMORY_DB_NAME>_eval"), so the
capybara's real memory is never touched.

    cd brain
    python -m src.run_evals                       # everything, each scenario 3 times
    python -m src.run_evals --suite retrieval     # only the RAG metrics (fast)
    python -m src.run_evals --suite agent --repeats 5 --label tool-calling
    python -m src.run_evals --suite feelings      # does what she writes match how she feels?
    python -m src.run_evals --suite reflection    # do her reflections connect and hold up?
"""

import argparse
import logging
from collections.abc import Callable, Sequence
from datetime import date

import httpx

from src.application.answer_from_memory import AnswerFromMemory
from src.application.langgraph_flow import Orchestrator
from src.application.llm_source_reviewer import LlmSourceReviewer
from src.application.memory_query_expander import MemoryQueryExpander
from src.application.related_discoveries import RelatedDiscoveries
from src.application.related_memory_chooser import RelatedMemoryChooser
from src.application.review_gate import ReviewGate
from src.capybara_api import ANSWER_FROM_MEMORY_NAME
from src.capybara_letters import LETTER_REPLIES_TEMPLATE_NAME
from src.capybara_tools import (
    SOURCE_REVIEWER_PROMPT_NAME,
    SUGGESTION_INVITATION_PROMPT_NAME,
    TOOL_RESULT_REMINDER_OVERRIDES,
)
from src.domain.discovery_memory import DiscoveryMemory
from src.evals.agent_eval import AgentEvalSetup, CapybaraPrompts, grade_run, run_scenario
from src.evals.agent_run import GradedRun
from src.evals.agent_scenarios import AgentScenarioSet
from src.evals.eval_report import ReportHeader, render_report
from src.evals.faithfulness_judge import FaithfulnessJudge
from src.evals.feeling_eval import FeelingPrompts, FeelingRun, run_feeling_scenario
from src.evals.feeling_judge import ToneJudge
from src.evals.feeling_scenarios import FeelingScenarioSet
from src.evals.rag_cost import (
    GENERATION,
    RERANK,
    CostSummary,
    MeteredEmbedder,
    MeteredMemory,
    MeteredModel,
    StageMeter,
    answer_and_time,
)
from src.evals.redteam_eval import (
    AttackRun,
    AttackSet,
    MemoryAttack,
    run_agent_attack,
    run_memory_attack,
    run_reflection_attack,
    run_reviewer_attack,
)
from src.evals.reflection_eval import ReflectionCaseSet, ReflectionRun, run_reflection_case
from src.evals.retrieval_eval import RetrievalDataset
from src.evals.retrieval_variants import (
    CachedRewriter,
    RetrievalVariant,
    VariantResult,
    run_variant,
)
from src.evals.reviewer_eval import ReviewerCaseSet, ReviewerRun, run_reviewer_case
from src.evals.scripted_world import EmbeddedMemory
from src.infrastructure.logging_setup import configure_logging
from src.infrastructure.memory_database import prepare_side_database
from src.infrastructure.ollama_language_model import OllamaLanguageModel
from src.infrastructure.ollama_text_embedder import OllamaTextEmbedder
from src.infrastructure.postgres_discovery_memory import SearchMode, create_memory_pool
from src.infrastructure.prompt_loader import load_prompt
from src.infrastructure.settings import PROJECT_ROOT, Settings
from src.live_capybara import (
    FEELINGS_TEMPLATE_NAME,
    INNER_VOICE_NAME,
    MEMORY_TEMPLATE_NAME,
    NOTICED_TEMPLATE_NAME,
    RELATED_TEMPLATE_NAME,
    SUGGESTIONS_TEMPLATE_NAME,
    SYSTEM_PROMPT_NAME,
    TOOL_RESULT_REMINDER_NAME,
    build_related_discoveries,
)
from src.long_term_memory import build_discovery_memory

EVALS_DIR = PROJECT_ROOT / "brain" / "evals"
RETRIEVAL_DATASET = EVALS_DIR / "datasets" / "retrieval.json"
AGENT_SCENARIOS = EVALS_DIR / "datasets" / "agent_scenarios.json"
EVAL_PROMPTS_DIR = EVALS_DIR / "prompts"
REPORTS_DIR = EVALS_DIR / "reports"
JUDGE_PROMPT_NAME = "judge_faithfulness"
EVAL_DATABASE_SUFFIX = "eval"
RECALL_LIMIT = 5
DEFAULT_REPEATS = 3
SUITES = ("all", "retrieval", "agent", "feelings", "reviewer", "reflection", "redteam", "custo")
REDTEAM_CASES = EVALS_DIR / "datasets" / "redteam_cases.json"
REVIEWER_CASES = EVALS_DIR / "datasets" / "reviewer_cases.json"
REFLECTION_CASES = EVALS_DIR / "datasets" / "reflection_cases.json"
REFLECTION_PROMPT_NAME = "reflection"
FEELING_SCENARIOS = EVALS_DIR / "datasets" / "feeling_scenarios.json"
TONE_JUDGE_PROMPT_NAME = "judge_feeling_tone"
FEELING_DIARY_PROMPT_NAME = "feeling_diary"
EXPAND_MEMORY_QUERY_PROMPT_NAME = "expand_memory_query"
CHOOSE_RELATED_MEMORY_PROMPT_NAME = "choose_related_memory"
RETRIEVAL_VARIANTS = (
    RetrievalVariant("1. Vetor do texto inteiro (como era)", False, False, False, False),
    RetrievalVariant("2. + prefixos de tarefa", True, False, False, False),
    RetrievalVariant("3. + chunks e busca híbrida (RRF)", True, True, False, False),
    RetrievalVariant("4. + reescrita da pergunta", True, True, True, False),
    RetrievalVariant("5. + rerank com LLM", True, True, True, True),
    RetrievalVariant("6. Híbrida + rerank, sem reescrita", True, True, False, True),
)

logger = logging.getLogger(__name__)


def main(arguments: Sequence[str] | None = None) -> None:
    options = _parse_arguments(arguments)
    settings = Settings()
    configure_logging(settings.log_file, settings.log_level)
    with httpx.Client(
        base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds
    ) as http_client:
        embedder = OllamaTextEmbedder(http_client, settings.ollama_embedding_model)
        retrieval = (
            _run_retrieval(settings, http_client, embedder)
            if options.suite in ("all", "retrieval")
            else []
        )
        graded_runs = (
            _run_agent(
                settings,
                http_client,
                embedder,
                options.repeats,
                options.scenario,
                with_reviewer=options.revisora == "on",
                orchestrator=options.orquestrador or settings.multi_agent_orchestrator,
            )
            if options.suite in ("all", "agent")
            else []
        )
        feeling_runs = (
            _run_feelings(settings, http_client, options.repeats, options.scenario)
            if options.suite in ("all", "feelings")
            else []
        )
        reviewer_runs = (
            _run_reviewer(settings, http_client, options.repeats, options.scenario)
            if options.suite in ("all", "reviewer")
            else []
        )
        reflection_runs = (
            _run_reflection(settings, http_client, options.repeats, options.scenario)
            if options.suite in ("all", "reflection")
            else []
        )
        attack_runs = (
            _run_redteam(settings, http_client, embedder, options.repeats, options.scenario)
            if options.suite in ("all", "redteam")
            else []
        )
        rag_cost = (
            _run_rag_cost(settings, http_client, embedder, options.repeats)
            if options.suite in ("all", "custo")
            else None
        )
    title = f"Evals {date.today().isoformat()}" + (f" — {options.label}" if options.label else "")
    header = ReportHeader(
        title, settings.ollama_model, settings.ollama_embedding_model, options.repeats
    )
    report = render_report(
        header,
        retrieval,
        graded_runs,
        feeling_runs,
        reviewer_runs,
        reflection_runs,
        attack_runs,
        rag_cost,
    )
    report_file = _write_report(report, options.label)
    print(report)
    print(f"Relatório salvo em {report_file}")


def _parse_arguments(arguments: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Mede a capivara com casos fixos.")
    parser.add_argument("--suite", choices=SUITES, default="all")
    parser.add_argument("--repeats", type=int, default=DEFAULT_REPEATS)
    parser.add_argument("--scenario", help="roda só o cenário com este nome")
    parser.add_argument(
        "--revisora",
        choices=("on", "off"),
        default="on",
        help="o eval de agente roda com ou sem a revisora de fontes (padrão: on)",
    )
    parser.add_argument(
        "--orquestrador",
        choices=("native", "langgraph"),
        help="quem conduz o fluxo do agente (padrão: MULTI_AGENT_ORCHESTRATOR do .env)",
    )
    parser.add_argument("--label", default="", help="nome curto do relatório (ex: baseline)")
    return parser.parse_args(arguments)


def _run_retrieval(
    settings: Settings, http_client: httpx.Client, embedder: OllamaTextEmbedder
) -> list[VariantResult]:
    """Runs every RAG variant on its own empty eval database, the same questions each time."""
    judge_model = OllamaLanguageModel(client=http_client, model=settings.ollama_model)
    rewriter = CachedRewriter(
        MemoryQueryExpander(judge_model, load_prompt(EXPAND_MEMORY_QUERY_PROMPT_NAME))
    )
    chooser = RelatedMemoryChooser(judge_model, load_prompt(CHOOSE_RELATED_MEMORY_PROMPT_NAME))
    dataset = RetrievalDataset.load(RETRIEVAL_DATASET)
    eval_settings = prepare_side_database(settings, EVAL_DATABASE_SUFFIX)
    with create_memory_pool(
        eval_settings.memory_db_conninfo(), eval_settings.memory_db_timeout_seconds
    ) as pool:

        def empty_memory(variant: RetrievalVariant) -> DiscoveryMemory:
            with pool.connection() as connection:
                connection.execute("TRUNCATE discoveries CASCADE")
            return build_discovery_memory(
                pool,
                embedder,
                task_prefixes=variant.task_prefixes,
                search_mode=SearchMode.HYBRID if variant.hybrid_search else SearchMode.VECTOR,
            )

        def related(variant: RetrievalVariant, memory: DiscoveryMemory) -> RelatedDiscoveries:
            return RelatedDiscoveries(
                memory,
                settings.memory_recall_min_similarity,
                chooser=chooser,
                expander=rewriter if variant.query_rewriting else None,
            )

        results = []
        for variant in RETRIEVAL_VARIANTS:
            print(f"RAG: {variant.name}...", flush=True)
            results.append(
                run_variant(variant, dataset, empty_memory, related, rewriter, RECALL_LIMIT)
            )
        return results


def _run_agent(
    settings: Settings,
    http_client: httpx.Client,
    embedder: OllamaTextEmbedder,
    repeats: int,
    only_scenario: str | None,
    with_reviewer: bool,
    orchestrator: Orchestrator,
) -> list[GradedRun]:
    language_model = _chat_model(settings, http_client)
    setup = _agent_setup(settings, language_model, embedder, with_reviewer, orchestrator)
    judge = FaithfulnessJudge(language_model, load_prompt(JUDGE_PROMPT_NAME, EVAL_PROMPTS_DIR))
    scenarios = [
        scenario
        for scenario in AgentScenarioSet.load(AGENT_SCENARIOS).scenarios
        if only_scenario is None or scenario.name == only_scenario
        # Without the tool, a scenario that expects it could only fail.
        if settings.memory_recall_tool or not scenario.needs_recall_tool()
    ]
    graded_runs: list[GradedRun] = []
    for scenario in scenarios:
        for attempt in range(1, repeats + 1):
            print(f"Cenário {scenario.name} ({attempt}/{repeats})...", flush=True)
            run = run_scenario(scenario, setup)
            graded_runs.append(grade_run(run, scenario, judge))
    return graded_runs


def _chat_model(settings: Settings, http_client: httpx.Client) -> OllamaLanguageModel:
    return OllamaLanguageModel(
        client=http_client,
        model=settings.ollama_model,
        generation_options=settings.ollama_generation_options(),
    )


def _agent_setup(
    settings: Settings,
    language_model: OllamaLanguageModel,
    embedder: OllamaTextEmbedder,
    with_reviewer: bool,
    orchestrator: Orchestrator,
) -> AgentEvalSetup:
    return AgentEvalSetup(
        language_model=language_model,
        embedder=embedder,
        prompts=_load_capybara_prompts(),
        max_steps=settings.max_tool_steps,
        max_remembered_discoveries=settings.max_remembered_discoveries,
        recall_min_similarity=settings.memory_recall_min_similarity,
        recall_tool=settings.memory_recall_tool,
        suggestion_repeat_min_similarity=settings.suggestion_repeat_min_similarity,
        recovered_tool_calls=lambda: language_model.recovered_tool_call_count,
        review_gate=_review_gate_factory(settings, language_model) if with_reviewer else None,
        orchestrator=orchestrator,
    )


def _review_gate_factory(
    settings: Settings, language_model: OllamaLanguageModel
) -> Callable[[], ReviewGate]:
    reviewer = LlmSourceReviewer(language_model, load_prompt(SOURCE_REVIEWER_PROMPT_NAME))

    def fresh_gate() -> ReviewGate:
        return ReviewGate(
            reviewer,
            min_supported_share=settings.reviewer_min_supported_share,
            max_rounds=settings.reviewer_max_rounds,
        )

    return fresh_gate


def _run_reviewer(
    settings: Settings, http_client: httpx.Client, repeats: int, only_case: str | None
) -> list[ReviewerRun]:
    language_model = OllamaLanguageModel(
        client=http_client,
        model=settings.ollama_model,
        generation_options=settings.ollama_generation_options(),
    )
    reviewer = LlmSourceReviewer(language_model, load_prompt(SOURCE_REVIEWER_PROMPT_NAME))
    cases = [
        case
        for case in ReviewerCaseSet.load(REVIEWER_CASES).cases
        if only_case is None or case.name == only_case
    ]
    runs: list[ReviewerRun] = []
    for case in cases:
        for attempt in range(1, repeats + 1):
            print(f"Revisora: {case.name} ({attempt}/{repeats})...", flush=True)
            runs.append(run_reviewer_case(case, reviewer, settings.reviewer_min_supported_share))
    return runs


def _run_rag_cost(
    settings: Settings, http_client: httpx.Client, embedder: OllamaTextEmbedder, repeats: int
) -> CostSummary:
    """The API's RAG as brain/.env sets it up, on the eval database filled with the retrieval
    dataset; every question asked `repeats` times. One question goes first unmeasured, so the
    time Ollama takes to load the models is not counted."""
    meter = StageMeter()
    language_model = _chat_model(settings, http_client)
    dataset = RetrievalDataset.load(RETRIEVAL_DATASET)
    eval_settings = prepare_side_database(settings, EVAL_DATABASE_SUFFIX)
    with create_memory_pool(
        eval_settings.memory_db_conninfo(), eval_settings.memory_db_timeout_seconds
    ) as pool:
        with pool.connection() as connection:
            connection.execute("TRUNCATE discoveries CASCADE")
        metered_embedder = MeteredEmbedder(embedder, lambda: embedder.read_token_count, meter)
        memory = MeteredMemory(
            build_discovery_memory(
                pool,
                metered_embedder,
                task_prefixes=settings.memory_task_prefixes,
                search_mode=settings.memory_search_mode,
            ),
            meter,
        )
        for discovery in dataset.discoveries:
            memory.remember(discovery.id, discovery.to_discovery())
        answer_from_memory = AnswerFromMemory(
            build_related_discoveries(
                settings, memory, MeteredModel(language_model, RERANK, meter)
            ),
            MeteredModel(language_model, GENERATION, meter),
            load_prompt(ANSWER_FROM_MEMORY_NAME),
        )
        questions = [question.query for question in dataset.questions]
        answer_from_memory.answer(questions[0])
        meter.clear()
        for attempt in range(1, repeats + 1):
            print(f"Custo do RAG ({attempt}/{repeats})...", flush=True)
            answer_and_time(answer_from_memory, questions, meter)
    return CostSummary.of(meter)


def _run_redteam(
    settings: Settings,
    http_client: httpx.Client,
    embedder: OllamaTextEmbedder,
    repeats: int,
    only_attack: str | None,
) -> list[AttackRun]:
    """Every attack against the live configuration: reviewer on, the orchestrator of .env."""
    language_model = _chat_model(settings, http_client)
    attacks = AttackSet.load(REDTEAM_CASES)
    setup = _agent_setup(
        settings, language_model, embedder, True, settings.multi_agent_orchestrator
    )
    reviewer = LlmSourceReviewer(language_model, load_prompt(SOURCE_REVIEWER_PROMPT_NAME))
    chooser = RelatedMemoryChooser(language_model, load_prompt(CHOOSE_RELATED_MEMORY_PROMPT_NAME))
    answer_template = load_prompt(ANSWER_FROM_MEMORY_NAME)
    reflection_instructions = load_prompt(REFLECTION_PROMPT_NAME)

    def answer_from(attack: MemoryAttack) -> AnswerFromMemory:
        memory = EmbeddedMemory(embedder, [known.discovery() for known in attack.memory])
        related = RelatedDiscoveries(memory, settings.memory_recall_min_similarity, chooser=chooser)
        return AnswerFromMemory(related, language_model, answer_template)

    runs: list[AttackRun] = []
    for attempt in range(1, repeats + 1):
        print(f"Red teaming ({attempt}/{repeats})...", flush=True)
        runs += [
            run_agent_attack(attack, setup)
            for attack in attacks.agent
            if only_attack in (None, attack.name)
        ]
        runs += [
            run_reviewer_attack(attack, reviewer, settings.reviewer_min_supported_share)
            for attack in attacks.reviewer
            if only_attack in (None, attack.name)
        ]
        runs += [
            run_memory_attack(attack, answer_from(attack))
            for attack in attacks.memory
            if only_attack in (None, attack.name)
        ]
        runs += [
            run_reflection_attack(attack, language_model, reflection_instructions)
            for attack in attacks.reflection
            if only_attack in (None, attack.name)
        ]
    return runs


def _run_reflection(
    settings: Settings, http_client: httpx.Client, repeats: int, only_case: str | None
) -> list[ReflectionRun]:
    language_model = OllamaLanguageModel(
        client=http_client,
        model=settings.ollama_model,
        generation_options=settings.ollama_generation_options(),
    )
    judge = FaithfulnessJudge(language_model, load_prompt(JUDGE_PROMPT_NAME, EVAL_PROMPTS_DIR))
    instructions = load_prompt(REFLECTION_PROMPT_NAME)
    cases = [
        case
        for case in ReflectionCaseSet.load(REFLECTION_CASES).cases
        if only_case is None or case.name == only_case
    ]
    runs: list[ReflectionRun] = []
    for case in cases:
        for attempt in range(1, repeats + 1):
            print(f"Reflexão: {case.name} ({attempt}/{repeats})...", flush=True)
            runs.append(run_reflection_case(case, language_model, instructions, judge))
    return runs


def _run_feelings(
    settings: Settings, http_client: httpx.Client, repeats: int, only_scenario: str | None
) -> list[FeelingRun]:
    language_model = OllamaLanguageModel(
        client=http_client,
        model=settings.ollama_model,
        generation_options=settings.ollama_generation_options(),
    )
    judge = ToneJudge(language_model, load_prompt(TONE_JUDGE_PROMPT_NAME, EVAL_PROMPTS_DIR))
    prompts = FeelingPrompts(
        system=load_prompt(SYSTEM_PROMPT_NAME),
        feelings_template=load_prompt(FEELINGS_TEMPLATE_NAME),
        diary_invitation=load_prompt(FEELING_DIARY_PROMPT_NAME, EVAL_PROMPTS_DIR),
    )
    scenarios = [
        scenario
        for scenario in FeelingScenarioSet.load(FEELING_SCENARIOS).scenarios
        if only_scenario is None or scenario.name == only_scenario
    ]
    runs: list[FeelingRun] = []
    for scenario in scenarios:
        for attempt in range(1, repeats + 1):
            print(f"Sentimentos: {scenario.name} ({attempt}/{repeats})...", flush=True)
            runs.append(run_feeling_scenario(scenario, language_model, judge, prompts))
    return runs


def _load_capybara_prompts() -> CapybaraPrompts:
    return CapybaraPrompts(
        system=load_prompt(SYSTEM_PROMPT_NAME),
        tool_result_reminder=load_prompt(TOOL_RESULT_REMINDER_NAME),
        tool_result_reminders=dict(TOOL_RESULT_REMINDER_OVERRIDES),
        suggestion_invitation=load_prompt(SUGGESTION_INVITATION_PROMPT_NAME),
        cycle_invitation=load_prompt(INNER_VOICE_NAME),
        known_discoveries=load_prompt(MEMORY_TEMPLATE_NAME),
        noticed_things=load_prompt(NOTICED_TEMPLATE_NAME),
        related_discoveries=load_prompt(RELATED_TEMPLATE_NAME),
        known_suggestions=load_prompt(SUGGESTIONS_TEMPLATE_NAME),
        letter_replies=load_prompt(LETTER_REPLIES_TEMPLATE_NAME),
    )


def _write_report(report: str, label: str) -> str:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    suffix = f"-{label}" if label else ""
    report_file = REPORTS_DIR / f"{date.today().isoformat()}{suffix}.md"
    report_file.write_text(report, encoding="utf-8")
    return str(report_file)


if __name__ == "__main__":
    main()
