import pytest

from studio.loudness import (
    LoudnessError,
    LoudnessMeasurement,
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


def test_the_second_pass_aims_at_minus_14_lufs_with_the_measured_values() -> None:
    filter_text = normalizing_filter(LoudnessMeasurement(-16.8, -3.1, 4.2, -27.0, 0.1))

    assert filter_text == (
        "loudnorm=I=-14.0:TP=-1.5:LRA=11.0:measured_I=-16.8:measured_TP=-3.1"
        ":measured_LRA=4.2:measured_thresh=-27.0:offset=0.1:linear=true"
    )
