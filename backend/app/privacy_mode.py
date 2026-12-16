"""Where a language model may run: on this machine only, or also in the cloud.

RUNSENSE_PRIVACY_MODE=local keeps every prompt -- and so every athlete figure
a prompt carries -- on this machine: the coach, injury guidance, tone
selection and the workout write-ups all resolve to the local Ollama model or
to their fixed fallback text, whatever cloud keys the environment holds.

Unset or "cloud" keeps the previous behaviour (cloud first, local fallback).
Any other value is treated as local: a typo in a privacy switch must fail
closed, never open.

Weather lookups are not covered: they send only a city name, never athlete
data, and already degrade to cached and climatological values offline.
"""

from __future__ import annotations

import os
from typing import Literal

PrivacyMode = Literal["local", "cloud"]

_ENV = "RUNSENSE_PRIVACY_MODE"


def current() -> PrivacyMode:
    raw = os.environ.get(_ENV, "").strip().lower()
    if raw in ("", "cloud"):
        return "cloud"
    return "local"


def local_only() -> bool:
    return current() == "local"
