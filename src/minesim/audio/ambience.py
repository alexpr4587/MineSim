"""Procedural, seamless ambience beds for each layer and the weather."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from pydantic import ValidationError

from minesim.audio import synth
from minesim.audio.content import read_content_json
from minesim.core.schemas import AudioAmbience, ContentError

__all__ = ["ambience_length", "load_ambience_beds", "render_ambience"]

_SAMPLE_RATE = synth.SAMPLE_RATE
_SEAM_SECONDS = 0.25


def _samples(duration: float) -> int:
    return max(1, int(round(float(duration) * _SAMPLE_RATE)))


def _rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(int(seed) & ((1 << 63) - 1))


def _param(bed: AudioAmbience, name: str, default: float) -> float:
    try:
        return float(bed.params.get(name, default))
    except (TypeError, ValueError):
        return float(default)


def _slow_lfo(length: int, cycles: float, seed: int) -> np.ndarray:
    time = np.arange(length, dtype=np.float32) / np.float32(_SAMPLE_RATE)
    phase = float(seed % 997) * 0.013
    duration = max(0.01, length / _SAMPLE_RATE)
    angle = 2.0 * np.pi * float(cycles) * time / duration + phase
    return (0.5 + 0.5 * np.sin(angle)).astype(np.float32)


def _wind(total: int, seed: int, amount: float) -> np.ndarray:
    generator = _rng(seed)
    noise = generator.uniform(-1.0, 1.0, total).astype(np.float32)
    body = synth.one_pole_lowpass(noise, 420.0)
    air = synth.one_pole_lowpass(generator.uniform(-1.0, 1.0, total).astype(np.float32), 1400.0)
    swell = _slow_lfo(total, 3.0, seed)
    return (body * (0.55 + 0.45 * swell) + air * 0.22) * float(amount)


def _rain(total: int, seed: int, amount: float) -> np.ndarray:
    generator = _rng(seed)
    noise = generator.uniform(-1.0, 1.0, total).astype(np.float32)
    hiss = synth.one_pole_highpass(noise, 900.0)
    body = synth.one_pole_lowpass(noise, 3200.0)
    drops = np.zeros(total, dtype=np.float32)
    count = max(4, int(total / _SAMPLE_RATE * 9.0))
    for _ in range(count):
        start = int(generator.integers(0, max(1, total - 1)))
        length = min(total - start, int(0.03 * _SAMPLE_RATE))
        if length <= 0:
            continue
        time = np.arange(length, dtype=np.float32) / np.float32(_SAMPLE_RATE)
        frequency = float(generator.uniform(700.0, 2100.0))
        drop = np.sin(2.0 * np.pi * frequency * time) * np.exp(-time * 90.0)
        drops[start : start + length] += drop.astype(np.float32) * 0.18
    return (hiss * 0.45 + body * 0.35 + drops) * float(amount)


def _drip(total: int, seed: int, amount: float) -> np.ndarray:
    generator = _rng(seed + 17)
    drips = np.zeros(total, dtype=np.float32)
    count = max(2, int(total / _SAMPLE_RATE * 0.9))
    for _ in range(count):
        start = int(generator.integers(0, max(1, total - 1)))
        length = min(total - start, int(0.5 * _SAMPLE_RATE))
        if length <= 0:
            continue
        time = np.arange(length, dtype=np.float32) / np.float32(_SAMPLE_RATE)
        frequency = float(generator.uniform(520.0, 980.0))
        tone = np.sin(2.0 * np.pi * frequency * time) * np.exp(-time * 9.0)
        drips[start : start + length] += tone.astype(np.float32) * 0.25
    return synth.reverb(drips * float(amount), mix=0.35)


def _crackle(total: int, seed: int, amount: float) -> np.ndarray:
    generator = _rng(seed + 31)
    output = np.zeros(total, dtype=np.float32)
    count = max(3, int(total / _SAMPLE_RATE * 2.4))
    for _ in range(count):
        start = int(generator.integers(0, max(1, total - 1)))
        length = min(total - start, int(0.02 * _SAMPLE_RATE))
        if length <= 0:
            continue
        time = np.arange(length, dtype=np.float32) / np.float32(_SAMPLE_RATE)
        burst = generator.uniform(-1.0, 1.0, length).astype(np.float32) * np.exp(-time * 180.0)
        output[start : start + length] += burst * float(generator.uniform(0.08, 0.22))
    return synth.one_pole_highpass(output, 500.0) * float(amount)


def _hum(total: int, seed: int, amount: float, base: float) -> np.ndarray:
    time = np.arange(total, dtype=np.float32) / np.float32(_SAMPLE_RATE)
    phase = float(seed % 211) * 0.01
    low = np.sin(2.0 * np.pi * base * time + phase)
    low += 0.35 * np.sin(2.0 * np.pi * base * 1.5 * time + phase * 0.7)
    low += 0.18 * np.sin(2.0 * np.pi * base * 2.0 * time + phase * 1.3)
    swell = 0.7 + 0.3 * _slow_lfo(total, 1.0, seed + 5)
    return (low * swell).astype(np.float32) * float(amount)


def _air(total: int, seed: int, amount: float) -> np.ndarray:
    generator = _rng(seed + 47)
    noise = generator.uniform(-1.0, 1.0, total).astype(np.float32)
    airy = synth.one_pole_lowpass(synth.one_pole_highpass(noise, 120.0), 900.0)
    swell = _slow_lfo(total, 2.0, seed + 3)
    return airy * (0.4 + 0.6 * swell) * float(amount)


def _render_kind(bed: AudioAmbience, total: int, seed: int) -> np.ndarray:
    kind = bed.kind
    if kind == "wind":
        wind = _wind(total, seed, _param(bed, "wind", 0.55))
        birds = _air(total, seed + 9, _param(bed, "birds", 0.3) * 0.25)
        return wind + birds
    if kind == "rain":
        rain = _rain(total, seed, _param(bed, "rain", 1.0))
        wind = _wind(total, seed + 11, _param(bed, "wind", 0.25) * 0.4)
        return rain + wind
    if kind == "galleries":
        air = _air(total, seed, _param(bed, "air", 0.45) * 0.55)
        drips = _drip(total, seed, _param(bed, "drips", 0.6))
        return air + drips
    if kind == "deep":
        hum = _hum(total, seed, _param(bed, "hum", 0.5), 42.0)
        crackle = _crackle(total, seed, _param(bed, "crackle", 0.4))
        air = _air(total, seed + 2, 0.18)
        return hum + crackle + air
    if kind == "abyss":
        hum = _hum(total, seed, _param(bed, "hum", 0.7), 29.0)
        air = _air(total, seed + 4, _param(bed, "air", 0.5) * 0.6)
        return hum + air
    return _air(total, seed, 0.4)


def _stereo(mono: np.ndarray, seed: int) -> np.ndarray:
    if mono.ndim == 2:
        return mono.astype(np.float32)
    left = synth.pan(mono, -0.18)[:, 0]
    right = synth.pan(mono, 0.18)[:, 1]
    shift = max(1, min(mono.shape[0] // 2, int(0.011 * _SAMPLE_RATE) + int(seed % 7)))
    left = np.roll(left, shift)
    return np.stack([left, right], axis=1).astype(np.float32)


def _seamless(samples: np.ndarray, seam: int) -> np.ndarray:
    loop_length = samples.shape[0] - seam
    if loop_length <= 0:
        return samples
    loop = samples[:loop_length].copy()
    tail = samples[loop_length : loop_length + seam]
    count = min(seam, tail.shape[0], loop.shape[0])
    if count > 0:
        ramp = np.linspace(0.0, 1.0, count, dtype=np.float32)
        if loop.ndim == 2:
            ramp = ramp[:, None]
        loop[:count] = loop[:count] * ramp + tail[:count] * (1.0 - ramp)
    return loop.astype(np.float32)


def ambience_length(bed: AudioAmbience) -> int:
    """Return the exact number of frames in a rendered ambience loop."""
    return _samples(bed.duration)


def render_ambience(bed: AudioAmbience, seed: int = 0) -> np.ndarray:
    """Render a seamless stereo ambience loop for ``bed``."""
    seam = min(_samples(_SEAM_SECONDS), max(1, _samples(bed.duration) // 4))
    total = _samples(bed.duration) + seam
    mono = _render_kind(bed, total, int(seed))
    stereo = _stereo(mono, int(seed))
    stereo = synth.warm(stereo)
    loop = _seamless(stereo, seam)
    loop = synth.normalize(loop)
    return np.clip(loop * float(bed.gain), -1.0, 1.0).astype(np.float32)


def load_ambience_beds(content_dir: str | Path | None = None) -> dict[str, AudioAmbience]:
    """Load and validate ``audio_ambience.json``."""
    data: Any = read_content_json("audio_ambience.json", content_dir)
    if isinstance(data, dict):
        data = data.get("beds", data)
    if not isinstance(data, list):
        raise ContentError("audio_ambience.json: $: expected a list of beds")
    beds: dict[str, AudioAmbience] = {}
    for index, item in enumerate(data):
        identifier = item.get("id") if isinstance(item, dict) else None
        label = f" (id '{identifier}')" if identifier else ""
        try:
            bed = AudioAmbience.model_validate(item)
        except ValidationError as exc:
            errors = exc.errors(include_url=False)
            first = errors[0] if errors else {}
            location = ".".join(str(part) for part in first.get("loc", ()))
            path = f"$.{index}" + (f".{location}" if location else "")
            message = str(first.get("msg", "invalid value"))
            raise ContentError(f"audio_ambience.json: {path}{label}: {message}") from None
        if bed.id in beds:
            raise ContentError(f"audio_ambience.json: $.{index}.id: duplicate bed id '{bed.id}'")
        beds[bed.id] = bed
    return beds
