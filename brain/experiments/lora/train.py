"""Trains a LoRA adapter on Qwen2.5-0.5B-Instruct for the memory query rewrite.

Needs the finetune extra (pip install -e ".[finetune]" with the CUDA torch) and the pairs
from make_dataset.py. Run from brain/:
    python -m experiments.lora.train
"""

import json
from pathlib import Path

from datasets import Dataset
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

from experiments.lora.local_rewriter import ADAPTER_DIR, BASE_MODEL, rewrite_messages
from experiments.lora.make_dataset import DATA_DIR, EXPAND_PROMPT_NAME
from src.infrastructure.prompt_loader import load_prompt


def _load_split(path: Path, instructions: str) -> Dataset:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return Dataset.from_list(
        [
            {
                "prompt": rewrite_messages(instructions, row["input"]),
                "completion": [{"role": "assistant", "content": row["output"]}],
            }
            for row in rows
        ]
    )


def main() -> None:
    instructions = load_prompt(EXPAND_PROMPT_NAME)
    trainer = SFTTrainer(
        model=BASE_MODEL,
        args=SFTConfig(
            output_dir=str(ADAPTER_DIR.parent / "checkpoints"),
            num_train_epochs=3,
            per_device_train_batch_size=8,
            learning_rate=2e-4,
            lr_scheduler_type="cosine",
            bf16=True,
            logging_steps=5,
            eval_strategy="epoch",
            save_strategy="no",
            report_to="none",
            seed=42,
            # The Hub kernels need triton, which has no Windows build.
            model_init_kwargs={"use_kernels": False},
        ),
        train_dataset=_load_split(DATA_DIR / "train.jsonl", instructions),
        eval_dataset=_load_split(DATA_DIR / "test.jsonl", instructions),
        peft_config=LoraConfig(
            r=16,
            lora_alpha=32,
            lora_dropout=0.05,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
            task_type="CAUSAL_LM",
        ),
    )
    trainer.train()
    trainer.save_model(str(ADAPTER_DIR))
    print(f"Adapter salvo em {ADAPTER_DIR}")


if __name__ == "__main__":
    main()
