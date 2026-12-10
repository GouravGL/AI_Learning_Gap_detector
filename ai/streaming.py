"""Bounded streaming transports and previews of reviewed text only."""

import json
import re
from time import monotonic


class TeachingCancelled(Exception):
    """A learner left or stopped an in-flight teaching turn."""


def read_draft(stream, protocol, on_text, timeout):
    started = monotonic()
    pieces = []
    total = 0
    while True:
        if monotonic() - started > timeout:
            raise TimeoutError("Teaching response exceeded its deadline")
        line = stream.readline(64_001)
        total += len(line)
        if total > 256_000 or len(line) > 64_000:
            raise ValueError("Teaching stream too large")
        if not line:
            raise ValueError("Incomplete teaching stream")
        if protocol == "sse":
            if not line.startswith(b"data:"):
                continue
            line = line[5:].strip()
            if line == b"[DONE]":
                break
            record = json.loads(line)
            choices = record.get("choices", [])
            if not choices:
                continue
            piece = choices[0].get("delta", {}).get("content") or ""
            done = choices[0].get("finish_reason") == "stop"
        else:
            record = json.loads(line)
            piece = record.get("response", "")
            done = record.get("done") is True
        if not isinstance(piece, str):
            raise ValueError("Invalid teaching delta")
        pieces.append(piece)
        on_text(piece)
        if done:
            break
    return "".join(pieces)


def verified_previews(candidates, emit):
    raw = ""
    selected = ()

    def update(delta):
        nonlocal raw, selected
        raw += delta
        if len(raw) > 16_000:
            raise ValueError("Teaching draft exceeded its context limit")
        # Only complete integer references followed by a delimiter can select a fact.
        # Model-authored text is never emitted, even when a later field fails validation.
        matched = re.search(r'"statements"\s*:\s*\[\s*((?:\d+\s*[,\]]\s*){1,3})', raw)
        indices = (
            tuple(int(v) for v in re.findall(r"\d+", matched[1])) if matched else ()
        )
        if indices != selected and all(i < len(candidates) for i in indices):
            selected = indices
            emit("\n\n".join(candidates[i] for i in dict.fromkeys(indices)))
        else:
            emit(None)

    return update
