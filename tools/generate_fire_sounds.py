"""Generates the flower bed fire's two sound effects, procedurally, as 16-bit mono WAVs.

    python tools/generate_fire_sounds.py

- fire_crackle_loop.wav: a soft roar of filtered noise with random crackles and pops,
  made to loop without a seam (the end fades into the start).
- water_splash_steam.wav: a splash of water followed by the hiss of steam fading out.

Made only from random numbers and filters: no recording, so no license to follow. The
same seed always makes the same files.
"""

from pathlib import Path

import numpy as np
from numpy.typing import NDArray

SAMPLE_RATE = 44_100
SEED = 7
SOUNDS_DIR = Path(__file__).resolve().parent.parent / "world" / "assets" / "sounds"
LOOP_SECONDS = 6.0
LOOP_CROSSFADE_SECONDS = 0.5
CRACKLES_PER_SECOND = 9.0
SPLASH_SECONDS = 1.8
PEAK_LEVEL = 0.8

Samples = NDArray[np.float64]


def one_pole_low_pass(signal: Samples, cutoff_hz: float) -> Samples:
    """Keeps the low part of the sound: each sample moves a bit toward the input."""
    smoothing = np.exp(-2.0 * np.pi * cutoff_hz / SAMPLE_RATE)
    filtered = np.empty_like(signal)
    previous = 0.0
    for index, sample in enumerate(signal):
        previous = (1.0 - smoothing) * sample + smoothing * previous
        filtered[index] = previous
    return filtered


def high_pass(signal: Samples, cutoff_hz: float) -> Samples:
    return signal - one_pole_low_pass(signal, cutoff_hz)


def band(signal: Samples, low_hz: float, high_hz: float) -> Samples:
    return one_pole_low_pass(high_pass(signal, low_hz), high_hz)


def normalized(signal: Samples) -> Samples:
    return signal * (PEAK_LEVEL / np.max(np.abs(signal)))


def crackle(random: np.random.Generator, length: int) -> Samples:
    """One short snap: a burst of bright noise that dies in a few milliseconds."""
    decay_seconds = random.uniform(0.002, 0.012)
    time = np.arange(length) / SAMPLE_RATE
    burst = random.standard_normal(length) * np.exp(-time / decay_seconds)
    return high_pass(burst, random.uniform(800.0, 3000.0)) * random.uniform(0.2, 1.0)


def fire_crackle_loop(random: np.random.Generator) -> Samples:
    crossfade = int(LOOP_CROSSFADE_SECONDS * SAMPLE_RATE)
    length = int(LOOP_SECONDS * SAMPLE_RATE) + crossfade
    roar = band(random.standard_normal(length), 60.0, 500.0)
    # The roar breathes slowly, like flames moving.
    time = np.arange(length) / SAMPLE_RATE
    roar *= 0.7 + 0.3 * np.sin(2.0 * np.pi * 0.37 * time) * np.sin(2.0 * np.pi * 0.11 * time + 1.0)
    roar = normalized(roar) * 0.35
    snaps = np.zeros(length)
    snap_length = int(0.04 * SAMPLE_RATE)
    for _ in range(int(CRACKLES_PER_SECOND * LOOP_SECONDS)):
        start = random.integers(0, length - snap_length)
        snaps[start : start + snap_length] += crackle(random, snap_length)
    sound = roar + normalized(snaps) * 0.6
    # The extra tail fades into the start, so the loop point is not heard.
    fade_in = np.linspace(0.0, 1.0, crossfade)
    looped = sound[: length - crossfade].copy()
    tail = sound[length - crossfade :]
    looped[:crossfade] = looped[:crossfade] * fade_in + tail * (1.0 - fade_in)
    return normalized(looped)


def water_splash_steam(random: np.random.Generator) -> Samples:
    length = int(SPLASH_SECONDS * SAMPLE_RATE)
    time = np.arange(length) / SAMPLE_RATE
    splash = band(random.standard_normal(length), 200.0, 2500.0) * np.exp(-time / 0.12)
    # A few drops falling back right after the splash.
    for _ in range(14):
        start = random.integers(int(0.05 * SAMPLE_RATE), int(0.6 * SAMPLE_RATE))
        drop_length = int(0.03 * SAMPLE_RATE)
        drop_time = np.arange(drop_length) / SAMPLE_RATE
        drop = band(random.standard_normal(drop_length), 600.0, 4000.0) * np.exp(-drop_time / 0.008)
        splash[start : start + drop_length] += drop * random.uniform(0.1, 0.4)
    # The steam hisses in as the splash ends and fades away slowly.
    hiss_envelope = np.clip(time / 0.15, 0.0, 1.0) * np.exp(-time / 0.6)
    hiss = high_pass(random.standard_normal(length), 3500.0) * hiss_envelope
    sound = normalized(splash) + normalized(hiss) * 0.45
    fade_out = np.clip((SPLASH_SECONDS - time) / 0.2, 0.0, 1.0)
    return normalized(sound * fade_out)


def write_wav(path: Path, samples: Samples) -> None:
    """16-bit PCM, mono: a 44-byte header, then the samples."""
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes()
    header = b"".join(
        [
            b"RIFF",
            (36 + len(pcm)).to_bytes(4, "little"),
            b"WAVEfmt ",
            (16).to_bytes(4, "little"),
            (1).to_bytes(2, "little"),
            (1).to_bytes(2, "little"),
            SAMPLE_RATE.to_bytes(4, "little"),
            (SAMPLE_RATE * 2).to_bytes(4, "little"),
            (2).to_bytes(2, "little"),
            (16).to_bytes(2, "little"),
            b"data",
            len(pcm).to_bytes(4, "little"),
        ]
    )
    path.write_bytes(header + pcm)


def main() -> None:
    random = np.random.default_rng(SEED)
    SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
    write_wav(SOUNDS_DIR / "fire_crackle_loop.wav", fire_crackle_loop(random))
    write_wav(SOUNDS_DIR / "water_splash_steam.wav", water_splash_steam(random))
    print(f"Sounds written to {SOUNDS_DIR}")


if __name__ == "__main__":
    main()
