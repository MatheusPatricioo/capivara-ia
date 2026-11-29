"""Loudness: the voice at about -14 LUFS, the level TikTok and Instagram play videos at.

LUFS measures how loud a sound feels over time, not only its peaks. ffmpeg's loudnorm
filter works best in two passes: the first only measures, the second applies the exact
correction in linear mode, so the voice keeps its natural dynamics instead of pumping.
"""

import json
import re
from dataclasses import dataclass

TARGET_LUFS = -14.0
TRUE_PEAK_DB = -1.5
LOUDNESS_RANGE = 11.0
JSON_BLOCK = re.compile(r"\{[^{}]*\}", re.DOTALL)


class LoudnessError(Exception):
    pass


@dataclass(frozen=True)
class LoudnessMeasurement:
    integrated_lufs: float
    true_peak_db: float
    loudness_range: float
    threshold: float
    target_offset: float


def measuring_filter() -> str:
    """The first pass: prints the measurement as JSON at the end of ffmpeg's output."""
    return f"loudnorm=I={TARGET_LUFS}:TP={TRUE_PEAK_DB}:LRA={LOUDNESS_RANGE}:print_format=json"


def parse_measurement(ffmpeg_output: str) -> LoudnessMeasurement:
    blocks = JSON_BLOCK.findall(ffmpeg_output)
    if not blocks:
        raise LoudnessError("O ffmpeg não informou a medição de volume")
    values = json.loads(blocks[-1])
    try:
        return LoudnessMeasurement(
            integrated_lufs=float(values["input_i"]),
            true_peak_db=float(values["input_tp"]),
            loudness_range=float(values["input_lra"]),
            threshold=float(values["input_thresh"]),
            target_offset=float(values["target_offset"]),
        )
    except (KeyError, ValueError) as error:
        raise LoudnessError(f"Medição de volume incompleta: {values}") from error


def normalizing_filter(measured: LoudnessMeasurement) -> str:
    """The second pass, with the first pass's numbers."""
    return (
        f"loudnorm=I={TARGET_LUFS}:TP={TRUE_PEAK_DB}:LRA={LOUDNESS_RANGE}"
        f":measured_I={measured.integrated_lufs}:measured_TP={measured.true_peak_db}"
        f":measured_LRA={measured.loudness_range}:measured_thresh={measured.threshold}"
        f":offset={measured.target_offset}:linear=true"
    )
