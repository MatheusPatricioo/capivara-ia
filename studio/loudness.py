"""Loudness: the voice at about -14 LUFS, the level TikTok and Instagram play videos at.

LUFS measures how loud a sound feels over time, not only its peaks. Two passes: the
first only measures (ffmpeg's loudnorm, which prints the numbers), the second applies one
fixed gain to reach the target and a limiter that holds the peaks under TRUE_PEAK_DB.

The gain is never left to loudnorm itself: when a quiet voice (a take at -38 LUFS) needs
so much gain that its peaks would pass the limit, loudnorm falls back to its dynamic mode,
which rides the volume up slowly through the video. A take then starts almost silent and
ends loud. A fixed gain with a limiter keeps the level the same from start to end.

Before that, the voice is leveled (VOICE_LEVELER): slow changes (her creator closer to or
farther from the microphone) are evened out, then a gentle compressor brings loud and soft
syllables closer, like podcast apps do.
"""

import json
import re
from dataclasses import dataclass

TARGET_LUFS = -14.0
TRUE_PEAK_DB = -1.5
LOUDNESS_RANGE = 11.0
# dynaudnorm: 400 ms frames smoothed over 21 of them (about 8 s), so short pauses are not
# pumped up; at most 12x (21.6 dB) of gain, aiming peaks at 90%; b=1 keeps it from fading
# the start and the end of the take in. acompressor: above -20 dB,
# 2.5:1, quick enough for syllables, slow enough not to flutter. Then the harsh treble
# the gain brings out: deesser tames the "s" and "x" only while they sound, and a gentle
# -3 dB shelf above 8 kHz softens what is left.
VOICE_LEVELER = (
    "highpass=f=80,"
    "dynaudnorm=f=400:g=21:p=0.9:m=12:b=1,"
    "acompressor=threshold=-20dB:ratio=2.5:attack=10:release=200,"
    "deesser=i=0.5:m=0.5:f=0.5,"
    "treble=g=-3:f=8000"
)
# alimiter works on sample peaks: a margin under TRUE_PEAK_DB leaves room for the peaks
# between samples (the true peak) and for the AAC encoder, which overshoots a little.
LIMIT_DB = TRUE_PEAK_DB - 1.0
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


def measuring_leveled_voice_filter() -> str:
    """The first pass for the voice: measured as it will sound, already leveled."""
    return f"{VOICE_LEVELER},{measuring_filter()}"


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
    """The second pass: the fixed gain from the first pass's numbers, then the limiter."""
    gain_db = TARGET_LUFS - measured.integrated_lufs
    limit = 10 ** (LIMIT_DB / 20)
    return f"volume={gain_db:.2f}dB,alimiter=limit={limit:.4f}:attack=5:release=50:level=disabled"


def leveling_voice_filter(measured: LoudnessMeasurement) -> str:
    """The voice's second pass: leveled the same way it was measured, then normalized."""
    return f"{VOICE_LEVELER},{normalizing_filter(measured)}"
