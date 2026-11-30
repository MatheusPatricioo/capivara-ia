import pytest

from studio.loudness import (
    VOICE_LEVELER,
    LoudnessError,
    LoudnessMeasurement,
    leveling_voice_filter,
    measuring_filter,
    measuring_leveled_voice_filter,
    normalizing_filter,
    parse_measurement,
)

FFMPEG_OUTPUT = """[Parsed_loudnorm_0 @ 000001]
{
	"input_i" : "-16.80",
	"input_tp" : "-3.10",
	"input_lra" : "4.20",
	"input_thresh" : "-27.00",
	"output_i" : "-14.10",
	"target_offset" : "0.10"
}
"""


def test_reads_the_measurement_ffmpeg_prints() -> None:
    assert parse_measurement(FFMPEG_OUTPUT) == LoudnessMeasurement(-16.8, -3.1, 4.2, -27.0, 0.1)


def test_fails_clearly_without_a_measurement() -> None:
    with pytest.raises(LoudnessError, match="não informou"):
        parse_measurement("Output #0, null")


def test_fails_clearly_with_an_incomplete_measurement() -> None:
    with pytest.raises(LoudnessError, match="incompleta"):
        parse_measurement('{"input_i" : "-16.80"}')


def test_the_second_pass_adds_the_gain_that_reaches_minus_14_lufs() -> None:
    filter_text = normalizing_filter(LoudnessMeasurement(-38.2, -21.4, 3.9, -48.5, 3.3))

    assert filter_text.startswith("volume=24.20dB,")


def test_the_second_pass_ends_with_a_limiter_under_the_peak_target() -> None:
    filter_text = normalizing_filter(LoudnessMeasurement(-16.8, -3.1, 4.2, -27.0, 0.1))

    assert filter_text.endswith("alimiter=limit=0.7499:attack=5:release=50:level=disabled")


def test_the_second_pass_never_leaves_the_gain_to_dynamic_loudnorm() -> None:
    filter_text = normalizing_filter(LoudnessMeasurement(-38.2, -21.4, 3.9, -48.5, 3.3))

    assert "loudnorm" not in filter_text


def test_the_voice_is_leveled_before_it_is_measured() -> None:
    assert measuring_leveled_voice_filter() == f"{VOICE_LEVELER},{measuring_filter()}"


def test_the_voice_is_leveled_the_same_way_before_its_gain() -> None:
    measured = LoudnessMeasurement(-20.0, -4.0, 3.0, -30.0, 0.0)

    assert leveling_voice_filter(measured) == f"{VOICE_LEVELER},{normalizing_filter(measured)}"
