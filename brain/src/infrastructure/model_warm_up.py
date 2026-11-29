"""Loads her model while the brain starts, so her creator's first message is not the one
that waits for the model to come from the disk."""

import logging
import threading
import time
from collections.abc import Callable
from typing import Protocol

from src.domain.language_model import LanguageModelError

logger = logging.getLogger(__name__)

THREAD_NAME = "model-warm-up"


class WarmableModel(Protocol):
    def warm_up(self) -> None: ...


def _do_nothing() -> None:
    pass


def warm_up_in_background(
    model: WarmableModel,
    clock: Callable[[], float] = time.monotonic,
    on_finished: Callable[[], None] = _do_nothing,
) -> threading.Thread:
    """Starts loading the model in a daemon thread and returns it at once.

    A failure is only logged: the model then loads on the first real call, as before.
    on_finished runs in that thread when the attempt ends, loaded or not, so whoever waits
    for her to wake up never waits forever.
    """
    thread = threading.Thread(
        target=_warm_up, args=(model, clock, on_finished), name=THREAD_NAME, daemon=True
    )
    thread.start()
    return thread


def _warm_up(
    model: WarmableModel, clock: Callable[[], float], on_finished: Callable[[], None]
) -> None:
    started_at = clock()
    try:
        model.warm_up()
        logger.info("Her model is loaded and ready (%.1fs)", clock() - started_at)
    except LanguageModelError as error:
        logger.warning("Could not load her model ahead of time: %s", error)
    finally:
        on_finished()
