import threading
import time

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


QUICK_WAIT_SECONDS = 0.05
LONG_WAIT_SECONDS = 5.0


def measure_wait(inbox: EmergencyInbox, seconds: float) -> float:
    started = time.monotonic()
    inbox.wait(seconds)
    return time.monotonic() - started


@pytest.fixture
def urgent_inbox() -> EmergencyInbox:
    return EmergencyInbox(Emergencies(), urgent_interval_seconds=QUICK_WAIT_SECONDS)


def test_waits_the_whole_pause_when_nothing_is_urgent(urgent_inbox: EmergencyInbox) -> None:
    assert measure_wait(urgent_inbox, QUICK_WAIT_SECONDS * 2) >= QUICK_WAIT_SECONDS * 2


def test_an_emergency_from_the_last_cycle_skips_the_pause(urgent_inbox: EmergencyInbox) -> None:
    urgent_inbox.start("flower_fire", FIRE_DESCRIPTION)

    assert measure_wait(urgent_inbox, LONG_WAIT_SECONDS) < 1.0


def test_an_emergency_that_starts_during_the_pause_ends_it(urgent_inbox: EmergencyInbox) -> None:
    starter = threading.Timer(
        QUICK_WAIT_SECONDS, urgent_inbox.start, args=("flower_fire", FIRE_DESCRIPTION)
    )
    starter.start()

    waited_seconds = measure_wait(urgent_inbox, LONG_WAIT_SECONDS)

    starter.join()
    assert waited_seconds < 1.0


def test_pauses_stay_short_while_the_emergency_goes_on(urgent_inbox: EmergencyInbox) -> None:
    urgent_inbox.start("flower_fire", FIRE_DESCRIPTION)
    urgent_inbox.wait(LONG_WAIT_SECONDS)

    assert measure_wait(urgent_inbox, LONG_WAIT_SECONDS) < 1.0
