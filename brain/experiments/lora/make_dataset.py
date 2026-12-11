"""Builds the training pairs for the LoRA experiment: (what she saw → search rewrite).

Distillation: qwen2.5:7b, the model she runs today, is the teacher. For each of her real
discoveries it first imagines a few ways she could have seen the subject in the world
(without its name), then rewrites each one with the production prompt. A small model is
later trained to copy the second step.

Discoveries about the subjects of the retrieval eval are left out, so the eval stays an
unseen test set. Run from brain/ with Ollama on:
    python -m experiments.lora.make_dataset
"""

import json
import random
import unicodedata
from pathlib import Path

import httpx

from src.application.memory_query_expander import QUERY_SCHEMA
from src.domain.language_model import ChatMessage, Role
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.ollama_language_model import OllamaLanguageModel
from src.infrastructure.prompt_loader import load_prompt
from src.infrastructure.settings import Settings

DATA_DIR = Path(__file__).parent / "data"
EXPAND_PROMPT_NAME = "expand_memory_query"
DESCRIPTIONS_PER_DISCOVERY = 3
TEST_SHARE = 0.15
SEED = 42
# Word stems of the 16 subjects in evals/datasets/retrieval.json: a discovery that mentions
# any of them would leak the test set into training.
EVAL_SUBJECT_STEMS = (
    "capivara",
    "vitoria",
    "victoria",
    "vaga-lume",
    "bioluminesc",
    "carvalho",
    "lua",
    "abelha",
    "girassol",
    "cogumelo",
    "joao-de-barro",
    "arco-iris",
    "tucano",
    "formiga",
    "estrela",
    "estelar",
    "nuvem",
    "pedra",
    "sapo",
)
DESCRIBE_INSTRUCTIONS = (
    "Uma capivara curiosa anda por um mundinho e repara nas coisas sem saber o nome delas. "
    "Dado um assunto, escreva {count} frases curtas, diferentes entre si, do jeito que ela "
    "contaria o que viu: o que aparece, a cor, o som, onde estava. Nunca diga o nome do "
    "assunto. Português do Brasil, no máximo doze palavras cada."
)
DESCRIPTIONS_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {"descriptions": {"type": "array", "items": {"type": "string"}}},
    "required": ["descriptions"],
}


def _plain(text: str) -> str:
    without_accents = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return without_accents.lower()


def _touches_eval_subject(title: str, topic: str) -> bool:
    text = _plain(f"{title} {topic}")
    return any(stem in text for stem in EVAL_SUBJECT_STEMS)


def _subjects(settings: Settings) -> tuple[list[str], int]:
    """Distinct real discovery titles outside the eval subjects, and how many were left out."""
    archive = MarkdownDiscoveryRepository(settings.discoveries_dir)
    kept: dict[str, str] = {}
    left_out = 0
    for file_name in archive.saved_file_names():
        discovery = archive.read(file_name)
        if _touches_eval_subject(discovery.title, discovery.topic):
            left_out += 1
            continue
        kept.setdefault(_plain(discovery.title), discovery.title)
    return sorted(kept.values()), left_out


def _describe(teacher: OllamaLanguageModel, subject: str) -> list[str]:
    reply = teacher.complete_json(
        [
            ChatMessage(
                Role.SYSTEM, DESCRIBE_INSTRUCTIONS.format(count=DESCRIPTIONS_PER_DISCOVERY)
            ),
            ChatMessage(Role.USER, subject),
        ],
        DESCRIPTIONS_SCHEMA,
    )
    descriptions = reply.data.get("descriptions")
    if not isinstance(descriptions, list):
        return []
    return [text.strip() for text in descriptions if isinstance(text, str) and text.strip()]


def _rewrite(teacher: OllamaLanguageModel, instructions: str, description: str) -> str | None:
    reply = teacher.complete_json(
        [ChatMessage(Role.SYSTEM, instructions), ChatMessage(Role.USER, description)],
        QUERY_SCHEMA,
    )
    rewrite = reply.data.get("query")
    return rewrite.strip() if isinstance(rewrite, str) and rewrite.strip() else None


def main() -> None:
    settings = Settings()
    subjects, left_out = _subjects(settings)
    print(f"{len(subjects)} assunto(s) para o treino; {left_out} descoberta(s) fora (eval).")
    instructions = load_prompt(EXPAND_PROMPT_NAME)
    pairs: list[dict[str, str]] = []
    with httpx.Client(
        base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds
    ) as http_client:
        teacher = OllamaLanguageModel(
            client=http_client,
            model=settings.ollama_model,
            generation_options=settings.ollama_generation_options(),
        )
        for subject in subjects:
            for description in _describe(teacher, subject)[:DESCRIPTIONS_PER_DISCOVERY]:
                rewrite = _rewrite(teacher, instructions, description)
                if rewrite is not None:
                    pairs.append({"subject": subject, "input": description, "output": rewrite})
            print(f"  {subject}: {len(pairs)} par(es) até agora", flush=True)
    # Split by subject, so no subject of the held-out pairs is seen in training.
    random.Random(SEED).shuffle(subjects)
    test_subjects = set(subjects[: max(1, round(len(subjects) * TEST_SHARE))])
    DATA_DIR.mkdir(exist_ok=True)
    for split, keep in (("train", False), ("test", True)):
        rows = [pair for pair in pairs if (pair["subject"] in test_subjects) == keep]
        with (DATA_DIR / f"{split}.jsonl").open("w", encoding="utf-8") as split_file:
            split_file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        print(f"{split}: {len(rows)} par(es)")


if __name__ == "__main__":
    main()
