"""The small model doing the memory query rewrite, with or without the LoRA adapter.

Shared by train.py (same messages in training and in use) and compare.py.
"""

from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
ADAPTER_DIR = Path(__file__).parent / "output" / "adapter"
MAX_NEW_TOKENS = 32


def rewrite_messages(instructions: str, subject: str) -> list[dict[str, str]]:
    """The production prompt as system message and what she saw as user message. The small
    model answers with the bare search text, not the JSON the 7b is held to by Ollama."""
    return [
        {"role": "system", "content": instructions},
        {"role": "user", "content": subject},
    ]


class LocalRewriter:
    """Same contract as MemoryQueryExpander.expand: the subject followed by its rewrite."""

    def __init__(self, instructions: str, adapter_dir: Path | None = None) -> None:
        self._instructions = instructions
        self._tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
        model = AutoModelForCausalLM.from_pretrained(BASE_MODEL, dtype=torch.bfloat16)
        if adapter_dir is not None:
            from peft import PeftModel

            model = PeftModel.from_pretrained(model, adapter_dir)
        self._model = model.to("cuda").eval()

    def rewrite(self, subject: str) -> str:
        prompt = self._tokenizer.apply_chat_template(
            rewrite_messages(self._instructions, subject),
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=True,
        ).to("cuda")
        with torch.no_grad():
            output = self._model.generate(**prompt, max_new_tokens=MAX_NEW_TOKENS, do_sample=False)
        new_tokens = output[0][prompt["input_ids"].shape[1] :]
        text = self._tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
        # The base model sometimes adds a second line of chat; only the first is the search.
        return text.splitlines()[0].strip(' "') if text else ""

    def expand(self, subject: str) -> str:
        rewrite = self.rewrite(subject)
        return f"{subject} {rewrite}" if rewrite else subject
