import threading

import pytest

from src.application.emergency_inbox import EmergencyInbox
from src.domain.emergency import Emergencies, Emergency

FIRE_DESCRIPTION = "o canteiro de flores está pegando fogo"
THREAD_COUNT = 8
REPORTS_PER_THREAD = 200


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def inbox(clock: FakeClock) -> EmergencyInbox:
    return EmergencyInbox(Emergencies(), clock=clock)


def test_an_emergency_starts_at_the_clock_time(inbox: EmergencyInbox, clock: FakeClock) -> None:
    clock.now = 42.0

    inbox.start("flower_fire", FIRE_DESCRIPTION)

    assert inbox.active() == (Emergency("flower_fire", FIRE_DESCRIPTION, 42.0),)


def test_a_repeated_start_is_reported_as_not_new(inbox: EmergencyInbox) -> None:
    inbox.start("flower_fire", FIRE_DESCRIPTION)

    assert inbox.start("flower_fire", FIRE_DESCRIPTION) is False


def test_an_ended_emergency_leaves_the_inbox(inbox: EmergencyInbox) -> None:
    inbox.start("flower_fire", FIRE_DESCRIPTION)

    inbox.end("flower_fire")

    assert inbox.active() == ()


def test_reports_from_many_threads_start_the_emergency_only_once(inbox: EmergencyInbox) -> None:
    new_starts: list[bool] = []
    new_starts_lock = threading.Lock()

    def report_many_times() -> None:
        for _ in range(REPORTS_PER_THREAD):
            is_new = inbox.start("flower_fire", FIRE_DESCRIPTION)
            with new_starts_lock:
                new_starts.append(is_new)

    threads = [threading.Thread(target=report_many_times) for _ in range(THREAD_COUNT)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert new_starts.count(True) == 1
