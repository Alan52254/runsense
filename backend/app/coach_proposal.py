"""Coach Proposal: a Ranked Plan the Athlete has not accepted yet.

This is the whole of the language model's influence on computation. It may
state facts about the Athlete's situation -- how long they have, how hot the
day is, what they are feeling -- and nothing else. Those facts go through the
same Scenario Override schema every other caller uses, so the model cannot
state a distance, a duration, a pace, an intensity, or a workout type: those
fields do not exist (ADR 0002).

Every failure mode collapses to the same outcome: no proposal, and the
conversation carries on as explanation only. Malformed output, an
out-of-range value, a prescription attempt, a timeout, a provider outage --
all of them leave the Athlete's day exactly as it was. There is deliberately
no path that applies part of an override.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Mapping, Protocol, Sequence

from pydantic import ValidationError

from app.plan_scenario import (
    AthleteFacts,
    ScenarioEvaluation,
    ScenarioOverride,
    evaluate_scenario,
    resolve_scenario,
)
from app.schemas import ScenarioOverrideRequest

logger = logging.getLogger("app.coach_proposal")


class ProposalOutcome(StrEnum):
    PROPOSED = "PROPOSED"
    # The model had nothing to propose -- an ordinary, expected result for a
    # question that is just a question.
    NO_PROPOSAL = "NO_PROPOSAL"
    # The model emitted something, and it was not a valid statement of facts.
    REJECTED_SHAPE = "REJECTED_SHAPE"
    # The model could not be reached at all.
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True)
class CoachProposal:
    evaluation: ScenarioEvaluation
    accepted: bool = False


@dataclass(frozen=True)
class ProposalResult:
    proposal: CoachProposal | None
    reason: ProposalOutcome


class ScenarioProposer(Protocol):
    """Whatever authors a candidate set of facts. Today, a language model."""

    def propose_override(
        self, messages: Sequence[Mapping[str, Any]], facts: AthleteFacts
    ) -> Mapping[str, Any] | None: ...


class CoachProposalService:
    def __init__(self, proposer: ScenarioProposer) -> None:
        self._proposer = proposer

    def propose(
        self, messages: Sequence[Mapping[str, Any]], facts: AthleteFacts
    ) -> ProposalResult:
        try:
            emitted = self._proposer.propose_override(messages, facts)
        except Exception:
            # An unreachable coach is not an error the Athlete should carry.
            logger.info("scenario proposer unavailable", exc_info=True)
            return ProposalResult(None, ProposalOutcome.UNAVAILABLE)

        override = validated_override(emitted)
        if override is None:
            reason = (
                ProposalOutcome.NO_PROPOSAL
                if emitted is None or emitted == {}
                else ProposalOutcome.REJECTED_SHAPE
            )
            return ProposalResult(None, reason)

        scenario = resolve_scenario(facts, override)
        return ProposalResult(
            CoachProposal(evaluation=evaluate_scenario(scenario)), ProposalOutcome.PROPOSED
        )


def validated_override(emitted: Any) -> ScenarioOverride | None:
    """Validate whole, or discard whole."""
    if not isinstance(emitted, Mapping) or not emitted:
        return None
    try:
        # The same boundary the HTTP endpoint uses: extra="forbid" plus the
        # absence of any prescription field.
        validated = ScenarioOverrideRequest(**dict(emitted))
    except (ValidationError, TypeError):
        logger.info("discarding malformed scenario override")
        return None

    override = ScenarioOverride(**validated.model_dump())
    # Facts that state nothing are not a proposal.
    return override if not override.is_empty() else None


_BODY_PART_TAG_RE = re.compile(r"部位[：:]\s*([^\s｜|,，。；;]+)")
_SEVERITY_TAG_RE = re.compile(r"不適程度[：:]\s*(輕微|輕度|中等|中度|嚴重|劇烈|MILD|MODERATE|SEVERE)", re.I)
# Require explicit Celsius unit (°C / ℃ / 度C) OR an explicit temperature cue before bare 「度」
# so joint angles like 「彎曲 90 度會痛」 are never misparsed as ambient temperature.
_TEMP_RE = re.compile(
    r"(?:(?:氣溫|溫度|台北|臺北|台中|臺中|高雄|台南|臺南|天氣)\s*[:：]?\s*(-?\d{1,2}(?:\.\d+)?)\s*(?:°\s*C|℃|度\s*C|度)|(-?\d{1,2}(?:\.\d+)?)\s*(?:°\s*C|℃|度\s*C))",
    re.I,
)
_HUMIDITY_RE = re.compile(r"(?:濕度|溼度|RH)\s*[:：]?\s*(\d{1,3}(?:\.\d+)?)\s*%", re.I)
_MINUTES_RE = re.compile(r"(?:只有|剩下|只有約|大約|約|有)\s*(\d{1,3})\s*(?:分鐘|分(?!段|圈|速|秒|析)|min)", re.I)

_SEVERITY_MAP: dict[str, str] = {
    "輕微": "MILD",
    "輕度": "MILD",
    "MILD": "MILD",
    "中等": "MODERATE",
    "中度": "MODERATE",
    "MODERATE": "MODERATE",
    "嚴重": "SEVERE",
    "劇烈": "SEVERE",
    "SEVERE": "SEVERE",
}


def extract_explicit_scenario_facts(
    messages: Sequence[Mapping[str, Any]],
    *,
    body_part: str | None = None,
    severity_band: str | None = None,
) -> dict[str, Any] | None:
    """Deterministically extract explicit scenario facts from the latest user turn.

    Stays strictly inside ADR-0002 bounds by validating every candidate dict
    through ``ScenarioOverrideRequest`` (extra="forbid"; zero prescription fields).
    """
    last_user = next(
        (str(m.get("content") or "") for m in reversed(messages) if m.get("role") == "user"),
        "",
    ).strip()
    candidate: dict[str, Any] = {}

    if body_part and str(body_part).strip():
        candidate["reported_body_part"] = str(body_part).strip()
    else:
        part_match = _BODY_PART_TAG_RE.search(last_user)
        if part_match:
            candidate["reported_body_part"] = part_match.group(1).strip()

    if severity_band and str(severity_band).strip():
        mapped = _SEVERITY_MAP.get(str(severity_band).strip().upper()) or _SEVERITY_MAP.get(
            str(severity_band).strip()
        )
        if mapped:
            candidate["reported_severity_band"] = mapped
    else:
        sev_match = _SEVERITY_TAG_RE.search(last_user)
        if sev_match:
            raw_sev = sev_match.group(1).strip()
            mapped = _SEVERITY_MAP.get(raw_sev.upper()) or _SEVERITY_MAP.get(raw_sev)
            if mapped:
                candidate["reported_severity_band"] = mapped

    # Validate optional regex-extracted weather/time fields individually so an
    # out-of-range prose number can never discard structured injury tags.
    optional_fields: dict[str, Any] = {}
    temp_match = _TEMP_RE.search(last_user)
    if temp_match:
        raw_temp = temp_match.group(1) or temp_match.group(2)
        if raw_temp is not None:
            optional_fields["temperature_c"] = float(raw_temp)

    hum_match = _HUMIDITY_RE.search(last_user)
    if hum_match:
        optional_fields["humidity_pct"] = float(hum_match.group(1))

    min_match = _MINUTES_RE.search(last_user)
    if min_match:
        optional_fields["available_minutes"] = int(min_match.group(1))

    for key, val in optional_fields.items():
        try:
            ScenarioOverrideRequest(**{key: val})
            candidate[key] = val
        except (ValidationError, TypeError):
            continue

    if not candidate:
        return None
    try:
        validated = ScenarioOverrideRequest(**candidate)
    except (ValidationError, TypeError):
        return None
    dumped = {k: v for k, v in validated.model_dump().items() if v is not None}
    return dumped or None
