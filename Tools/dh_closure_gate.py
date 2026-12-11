"""Experimental, offline Turkish B/P/M closure cues for the pinned DH preview."""

def parse_closures(trace: str, duration_ms: int) -> tuple[tuple[int, int], ...]:
    if len(trace.encode("utf-8")) > 4096:
        raise ValueError("Phoneme trace too large")
    events = []
    for line in trace.splitlines():
        parts = line.split()
        if not parts:
            continue
        if (len(parts) != 2 or not parts[0].isascii() or not parts[0].isdigit()
                or len(parts[0]) > 5 or len(parts[1]) > 12):
            raise ValueError("Expected milliseconds and a phoneme on each line")
        at = int(parts[0])
        if at > duration_ms or (events and at < events[-1][0]):
            raise ValueError("Phoneme times must be ordered and inside the WAV")
        events.append((at, parts[1]))
    spans = tuple((l, r) for (l, p), (r, _) in zip(events, events[1:])
                  if p.casefold() in {"b", "p", "m"} and l < r)
    if len(events) < 2 or not spans:
        raise ValueError("No timed B/P/M closures in phoneme trace")
    return spans


def apply_closures(coefficients, spans):
    """Keep the head frame clock, shift the mouth coefficients, ease B/P/M to zero."""
    import numpy as np

    warmup, lead, frame_ms, fade = 5, 3, 40, 24
    if coefficients.ndim != 2 or len(coefficients) <= warmup or not np.isfinite(coefficients).all():
        raise ValueError("Invalid DH audio coefficient sequence")
    output = coefficients.copy()
    for i in range(warmup, len(output)):
        at = (i - warmup) * frame_ms
        weight = max([0.0] + [max(0.0, min(1.0, (at - l + fade) / fade, (r - at + fade) / fade))
                              for l, r in spans])
        output[i] = coefficients[max(warmup, i - lead)] * (1.0 - weight)
    return output
