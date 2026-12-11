"""Compares the memory query rewriters on the retrieval eval (unseen in training).

Four ways to search the same 30 questions, with hybrid search and task prefixes on (the
production setup without rerank): no rewrite, qwen2.5:7b (today), Qwen2.5-0.5B base and
Qwen2.5-0.5B with the LoRA adapter. Needs Ollama, the eval database and the adapter.
Run from brain/:
    python -m experiments.lora.compare
"""

import gc
import statistics
import time
from collections.abc import Callable
from datetime import date

import httpx
import torch

from experiments.lora.local_rewriter import ADAPTER_DIR, LocalRewriter
from src.application.memory_query_expander import MemoryQueryExpander
from src.evals.retrieval_eval import RetrievalDataset, run_retrieval_eval
from src.evals.retrieval_metrics import RetrievalOutcome, mean_reciprocal_rank, recall_at_k
from src.infrastructure.memory_database import prepare_side_database
from src.infrastructure.ollama_language_model import OllamaLanguageModel
from src.infrastructure.ollama_text_embedder import OllamaTextEmbedder
from src.infrastructure.postgres_discovery_memory import SearchMode, create_memory_pool
from src.infrastructure.prompt_loader import load_prompt
from src.infrastructure.settings import Settings
from src.long_term_memory import build_discovery_memory
from src.run_evals import (
    EVAL_DATABASE_SUFFIX,
    EXPAND_MEMORY_QUERY_PROMPT_NAME,
    RECALL_LIMIT,
    REPORTS_DIR,
    RETRIEVAL_DATASET,
)

REPORT_NAME = "lora-reescrita"


class TimedRewrites:
    """Rewrites every question once, up front, timing each call."""

    def __init__(self, questions: list[str], expand: Callable[[str], str]) -> None:
        self.searched: dict[str, str] = {}
        self.seconds: list[float] = []
        for question in questions:
            started = time.perf_counter()
            self.searched[question] = expand(question)
            self.seconds.append(time.perf_counter() - started)


def _local_rewrites(questions: list[str], instructions: str, with_adapter: bool) -> TimedRewrites:
    rewriter = LocalRewriter(instructions, ADAPTER_DIR if with_adapter else None)
    rewriter.expand(questions[0])  # warm-up: the first generate pays CUDA start-up
    rewrites = TimedRewrites(questions, rewriter.expand)
    del rewriter
    gc.collect()
    torch.cuda.empty_cache()
    return rewrites


def main() -> None:
    settings = Settings()
    dataset = RetrievalDataset.load(RETRIEVAL_DATASET)
    questions = [question.query for question in dataset.questions]
    instructions = load_prompt(EXPAND_MEMORY_QUERY_PROMPT_NAME)
    with httpx.Client(
        base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds
    ) as http_client:
        teacher = MemoryQueryExpander(
            OllamaLanguageModel(client=http_client, model=settings.ollama_model), instructions
        )
        teacher.expand(questions[0])  # warm-up: loads the 7b into the GPU
        print("Reescrevendo com o 7b...", flush=True)
        rewriters: dict[str, TimedRewrites | None] = {
            "Sem reescrita": None,
            f"{settings.ollama_model} (hoje)": TimedRewrites(questions, teacher.expand),
        }
        print("Reescrevendo com o 0,5B base e com LoRA...", flush=True)
        rewriters["Qwen2.5-0.5B base"] = _local_rewrites(questions, instructions, False)
        rewriters["Qwen2.5-0.5B + LoRA"] = _local_rewrites(questions, instructions, True)

        embedder = OllamaTextEmbedder(http_client, settings.ollama_embedding_model)
        eval_settings = prepare_side_database(settings, EVAL_DATABASE_SUFFIX)
        results: dict[str, list[RetrievalOutcome]] = {}
        with create_memory_pool(
            eval_settings.memory_db_conninfo(), eval_settings.memory_db_timeout_seconds
        ) as pool:
            for name, rewrites in rewriters.items():
                print(f"Buscando: {name}...", flush=True)
                with pool.connection() as connection:
                    connection.execute("TRUNCATE discoveries CASCADE")
                memory = build_discovery_memory(
                    pool, embedder, task_prefixes=True, search_mode=SearchMode.HYBRID
                )
                results[name] = run_retrieval_eval(
                    memory,
                    dataset,
                    RECALL_LIMIT,
                    rewrite=rewrites.searched.__getitem__ if rewrites else None,
                )
    report = _render(settings.ollama_model, questions, rewriters, results)
    report_file = REPORTS_DIR / f"{date.today().isoformat()}-{REPORT_NAME}.md"
    report_file.write_text(report, encoding="utf-8")
    print(report)
    print(f"Relatório salvo em {report_file}")


def _render(
    teacher_model: str,
    questions: list[str],
    rewriters: dict[str, TimedRewrites | None],
    results: dict[str, list[RetrievalOutcome]],
) -> str:
    lines = [
        f"# Reescrita da busca: {teacher_model} × Qwen2.5-0.5B com e sem LoRA ({date.today()})",
        "",
        f"Eval de retrieval ({len(questions)} perguntas, nenhuma usada no treino), "
        "busca híbrida com prefixos, sem rerank.",
        "",
        "| Reescrita | recall@1 | recall@5 | MRR | latência mediana da reescrita |",
        "|---|---|---|---|---|",
    ]
    for name, outcomes in results.items():
        rewrites = rewriters[name]
        latency = f"{statistics.median(rewrites.seconds):.2f} s" if rewrites else "—"
        lines.append(
            f"| {name} | {recall_at_k(outcomes, 1):.2f} | {recall_at_k(outcomes, 5):.2f} "
            f"| {mean_reciprocal_rank(outcomes):.2f} | {latency} |"
        )
    named = [(name, rewrites) for name, rewrites in rewriters.items() if rewrites]
    lines += [
        "",
        "## O que cada um buscou",
        "",
        "| Pergunta | " + " | ".join(n for n, _ in named) + " |",
    ]
    lines.append("|---" * (len(named) + 1) + "|")
    for question in questions:
        cells = [
            rewrites.searched[question].removeprefix(question).strip() for _, rewrites in named
        ]
        lines.append(f"| {question} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
