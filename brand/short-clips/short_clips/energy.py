"""Choose an in-point from audio energy on a WAV fixture or extracted track."""

from __future__ import annotations

import math
import wave
from dataclasses import dataclass
from pathlib import Path

from short_clips.policy import SelectionPolicy


@dataclass(frozen=True)
class HookWindow:
    """One energy-search result."""

    start_sec: int
    duration_sec: int
    score: float
    needs_decision: bool
    reason: str


def read_mono_samples(path: Path) -> tuple[list[int], int]:
    """Return mono PCM samples and the sample rate of ``path``.

    Args:
        path: WAV file.

    Returns:
        Sample values and frames per second.

    Raises:
        ValueError: If the file is not 16-bit PCM.
        OSError: If ``path`` cannot be read.
    """
    with wave.open(str(path), "r") as handle:
        channels = handle.getnchannels()
        sample_width = handle.getsampwidth()
        sample_rate = handle.getframerate()
        frame_count = handle.getnframes()
        raw = handle.readframes(frame_count)
    if sample_width != 2:
        raise ValueError("energy search needs 16-bit PCM")
    samples = [
        int.from_bytes(raw[index : index + 2], "little", signed=True)
        for index in range(0, len(raw), 2)
    ]
    if channels == 1:
        return samples, sample_rate
    mono = []
    for index in range(0, len(samples), channels):
        chunk = samples[index : index + channels]
        mono.append(int(sum(chunk) / len(chunk)))
    return mono, sample_rate


def window_rms(samples: list[int], sample_rate: int, start_sec: float, duration_sec: float) -> float:
    """Return the root-mean-square amplitude of one time window."""
    start = max(0, int(start_sec * sample_rate))
    end = min(len(samples), int((start_sec + duration_sec) * sample_rate))
    window = samples[start:end]
    if not window:
        return 0.0
    total = sum(sample * sample for sample in window)
    return math.sqrt(total / len(window))


def window_has_long_silence(
    samples: list[int],
    sample_rate: int,
    start_sec: float,
    duration_sec: float,
    policy: SelectionPolicy,
) -> bool:
    """Return whether the window holds a quiet stretch longer than the policy limit."""
    hold = policy.avoid_fade.silence_hold_sec
    threshold = policy.avoid_fade.silence_rms
    step = 0.25
    quiet_for = 0.0
    cursor = start_sec
    end = start_sec + duration_sec
    while cursor < end:
        chunk = min(step, end - cursor)
        if window_rms(samples, sample_rate, cursor, chunk) < threshold:
            quiet_for += chunk
            if quiet_for > hold:
                return True
        else:
            quiet_for = 0.0
        cursor += chunk
    return False


def search_hook_window(
    path: Path,
    policy: SelectionPolicy,
    duration_sec: int | None = None,
) -> HookWindow:
    """Pick the highest-RMS window of the requested duration.

    Args:
        path: Mono or stereo WAV.
        policy: Duration, fade, and search parameters.
        duration_sec: Clip length. Defaults to the policy duration.

    Returns:
        The chosen window, or a flat-energy refusal.

    Raises:
        ValueError: If the WAV cannot be searched.
        OSError: If ``path`` cannot be read.
    """
    if policy.hook_window_search.metric != "rms":
        raise ValueError("hook_window_search metric must be rms")
    samples, sample_rate = read_mono_samples(path)
    duration_sec = policy.duration_sec if duration_sec is None else duration_sec
    source_sec = len(samples) / sample_rate
    start_min = policy.avoid_fade.skip_head_sec
    start_max = source_sec - policy.avoid_fade.skip_tail_sec - duration_sec
    span_limit = start_min + policy.hook_window_search.search_span_sec
    start_max = min(start_max, span_limit)
    if start_max < start_min:
        return HookWindow(
            start_sec=int(start_min),
            duration_sec=duration_sec,
            score=0.0,
            needs_decision=True,
            reason="source_too_short",
        )
    sample_count = max(2, policy.hook_window_search.sample_count)
    step = (start_max - start_min) / (sample_count - 1)
    starts = [start_min + index * step for index in range(sample_count)]
    scored = [
        (start, window_rms(samples, sample_rate, start, duration_sec))
        for start in starts
        if not window_has_long_silence(samples, sample_rate, start, duration_sec, policy)
    ]
    if not scored:
        return HookWindow(
            start_sec=int(round(starts[0])),
            duration_sec=duration_sec,
            score=0.0,
            needs_decision=True,
            reason="silence",
        )
    scores = [score for _start, score in scored]
    peak = max(scores)
    floor = min(scores)
    if peak <= 0 or (peak - floor) / peak < policy.hook_window_search.flat_energy_ratio:
        return HookWindow(
            start_sec=int(round(starts[0])),
            duration_sec=duration_sec,
            score=peak,
            needs_decision=True,
            reason="flat_energy",
        )
    best_start, best_score = max(scored, key=lambda item: (item[1], -item[0]))
    return HookWindow(
        start_sec=int(round(best_start)),
        duration_sec=duration_sec,
        score=best_score,
        needs_decision=False,
        reason="",
    )
