"""LLM Integration for RunSense: Supporting Groq Cloud LLM, Google Gemini, and Local Ollama.

Features:
1. Deterministic tone-variant selection (REQ-AI-006/007 whitelist validation).
2. Real-time Interactive AI Health & Running Coach Chat (REQ-AI-008) powered by Groq and Gemini.
"""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass, replace
from typing import Any, Iterator, Literal, Mapping

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from app import personas, privacy_mode
from app.coach_providers import (
    ProviderRefused,
    configured_coach_provider,
)

logger = logging.getLogger("app.llm_client")

_TIMEOUT_SECONDS = 8.0
_DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
COACH_UNAVAILABLE_MESSAGE = (
    "健康教練目前無法回覆。你的既有課表與固定安全分流結果都不會因此改變；"
    "請稍後再試。若症狀持續、加劇或出現警訊，請停止運動並尋求合格醫療專業人員協助。"
)

ToneVariantId = Literal["SUPPORTIVE_A", "SUPPORTIVE_B", "STEADY_A", "CAUTION_A", "NEUTRAL_FALLBACK"]
FALLBACK_TONE_VARIANT_ID: ToneVariantId = "NEUTRAL_FALLBACK"

_SYSTEM_PROMPT = (
    "You select a tone for a running coach message. Respond with ONLY a JSON "
    'object of the exact shape {"tone_variant_id": "<id>"} where <id> is one of: '
    "SUPPORTIVE_A, SUPPORTIVE_B, STEADY_A, CAUTION_A, NEUTRAL_FALLBACK. "
    "No other fields, no explanation, no free text."
)


class ToneSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tone_variant_id: ToneVariantId


def select_tone_variant(adjustment_reason_code: str, load_trend_direction: str) -> ToneVariantId:
    """Never raises -- returns neutral fallback on any connection or format failure."""
    user_prompt = f"adjustment_reason_code={adjustment_reason_code} load_trend_direction={load_trend_direction}"

    # 1. Try Groq API first if key provided
    groq_api_key = os.environ.get("GROQ_API_KEY")
    if groq_api_key and groq_api_key.startswith("gsk_") and not privacy_mode.local_only():
        try:
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    # llama-3.3-70b-versatile, hard-coded here before, has
                    # been retired by Groq; the model is configuration now
                    "model": os.environ.get("GROQ_MODEL") or "qwen/qwen3.8-27b",
                    "messages": [
                        {"role": "system", "content": _SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                },
                timeout=_TIMEOUT_SECONDS,
            )
            if resp.status_code == 200:
                raw_text = resp.json()["choices"][0]["message"]["content"]
                selection = ToneSelection.model_validate_json(raw_text)
                return selection.tone_variant_id
        except Exception as exc:
            logger.warning("groq_tone_selection_fallback reason=%s", type(exc).__name__)

    # 2. Fallback to Local Ollama
    base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
    model = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")

    try:
        response = httpx.post(
            f"{base_url}/api/generate",
            json={
                "model": model,
                "system": _SYSTEM_PROMPT,
                "prompt": user_prompt,
                "format": "json",
                "stream": False,
            },
            timeout=_TIMEOUT_SECONDS,
        )
        if response.status_code == 200:
            raw_text = response.json()["response"]
            selection = ToneSelection.model_validate_json(raw_text)
            return selection.tone_variant_id
    except Exception as exc:
        logger.warning("ollama_tone_selection_fallback reason=%s", type(exc).__name__)

    return FALLBACK_TONE_VARIANT_ID


# --- Interactive AI Health & Running Coach Chat ---

# Who the AI 健康教練 is and how it answers: app/personas/health_coach/.
_COACH_SYSTEM_INSTRUCTION = personas.system_prompt("health_coach", "consult")


def _value_or_missing(value: Any) -> Any:
    return value if value is not None else "資料不足"


def _context_block(context: dict[str, Any] | None) -> str:
    """The Athlete's facts as the coach sees them -- also the only data an
    answer's numbers may come from (_grounded)."""
    context_str = ""
    if context:
        injury_info = "目前無回報不適 (Normal)"
        if context.get("has_injury_issue"):
            injury_info = (
                f"回報部位: {context.get('body_part') or '關節/肌肉'} "
                f"(嚴重程度: {context.get('severity_band') or '資料不足'})"
            )

        rag_text = ""
        if context.get("rag_passages"):
            rag_lines = [
                f"- 《{passage['title']}》({passage['publisher']}): {passage['text']}"
                for passage in context["rag_passages"]
            ]
            rag_text = "\n\n【Graph RAG 運動醫學與生理學實證知識庫檢索結果】:\n" + "\n".join(rag_lines)

        recent_training = context.get("recent_training") or None
        recent_training_text = "\n- 近 28 天訓練摘要: 資料不足"
        if recent_training:
            activity_count = int(recent_training.get("activity_count") or 0)
            if activity_count == 0:
                recent_training_text = "\n- 近 28 天沒有完成活動紀錄"
            else:
                summary_parts = [
                    f"近 {int(recent_training.get('window_days') or 28)} 天共 {activity_count} 次",
                    f"總距離 {_value_or_missing(recent_training.get('total_distance_km'))} km",
                    f"總時長 {_value_or_missing(recent_training.get('total_duration_minutes'))} 分鐘",
                ]
                if recent_training.get("average_heart_rate_bpm") is not None:
                    summary_parts.append(
                        f"平均心率 {recent_training['average_heart_rate_bpm']} bpm"
                    )
                if recent_training.get("average_cadence_spm") is not None:
                    summary_parts.append(
                        f"平均步頻 {recent_training['average_cadence_spm']} spm"
                    )
                session_lines = []
                for activity in (recent_training.get("recent_activities") or [])[:3]:
                    metrics = [
                        str(activity.get("local_training_date") or "日期不明"),
                        f"{_value_or_missing(activity.get('distance_km'))} km",
                        f"{_value_or_missing(activity.get('duration_minutes'))} 分鐘",
                    ]
                    if activity.get("average_heart_rate_bpm") is not None:
                        metrics.append(f"平均心率 {activity['average_heart_rate_bpm']} bpm")
                    if activity.get("average_cadence_spm") is not None:
                        metrics.append(f"平均步頻 {activity['average_cadence_spm']} spm")
                    if activity.get("rpe") is not None:
                        metrics.append(f"RPE {activity['rpe']}")
                    session_lines.append("  - " + "；".join(metrics))
                recent_training_text = "\n- 近 28 天訓練摘要: " + "；".join(summary_parts)
                if session_lines:
                    recent_training_text += "\n- 最近 3 次完成活動（最多列 3 次）:\n" + "\n".join(session_lines)

        city = context.get("city") or "資料不足"
        temp = _value_or_missing(context.get("temperature"))
        hum = _value_or_missing(context.get("humidity"))
        acute = _value_or_missing(context.get("acute_load"))
        chronic = _value_or_missing(context.get("chronic_load"))
        load_ratio = _value_or_missing(context.get("load_ratio"))

        wellness = context.get("wellness")
        wellness_line = ""
        if isinstance(wellness, Mapping):
            w_parts: list[str] = []
            if wellness.get("resting_hr_bpm") is not None:
                delta_val = wellness.get("resting_hr_delta")
                delta_txt = f"（基線差 {delta_val}）" if delta_val is not None else ""
                w_parts.append(f"靜息心率 {wellness['resting_hr_bpm']} bpm{delta_txt}")
            if wellness.get("hrv_ms") is not None:
                status_val = wellness.get("hrv_status")
                status_txt = f"（{status_val}）" if status_val else ""
                w_parts.append(f"HRV {wellness['hrv_ms']} ms{status_txt}")
            if wellness.get("sleep_hours") is not None:
                w_parts.append(f"睡眠 {wellness['sleep_hours']} 小時")
            if wellness.get("body_battery_recent") is not None:
                w_parts.append(f"Body Battery {wellness['body_battery_recent']}")
            if w_parts:
                wellness_line = "\n- Garmin 每日恢復指標: " + "；".join(w_parts)

        react_obs_raw = str(context.get("react_observations") or "").strip()
        react_obs_block = (
            f"\n\n[ReAct 工具實測觀測結果]\n{react_obs_raw}"
            if react_obs_raw
            else ""
        )

        context_str = (
            "\n\n[跑者當前即時生理、天候與傷痛回報數據]\n"
            f"- 城市與即時天候: {city} ({temp}°C, 相對濕度 {hum}%)\n"
            f"- 7天短期負荷 (Acute Workload): {acute} AU\n"
            f"- 28天長期基準 (Chronic Workload): {chronic} AU\n"
            f"- 短長期負荷比 (ACWR Ratio): {load_ratio}\n"
            f"- 身體感知與傷痛回報: {injury_info}\n"
            f"- 固定安全分流結果: {_value_or_missing(context.get('triage_urgency'))}\n"
            f"- 分流規則版本: {_value_or_missing(context.get('triage_rule_version'))}\n"
            f"- 是否允許跑步: {_value_or_missing(context.get('triage_running_allowed'))}\n"
            f"- 固定下一步: {_value_or_missing(context.get('triage_next_step'))}\n"
            f"- 教練已安排的課表（今天）: {'、'.join(context.get('coach_assigned') or []) or '無'}\n"
            f"- 最近傳給教練的建議與教練的決定: {'；'.join(context.get('suggestion_outcomes') or []) or '無'}"
            f"{wellness_line}\n"
            f"{recent_training_text}\n"
            f"{rag_text}"
            f"{react_obs_block}\n"
        )
    return context_str


def _build_coach_messages(
    messages: list[dict[str, str]], context: dict[str, Any] | None
) -> list[dict[str, str]]:
    """Build the provider prompt once so sync and streaming cannot drift."""
    return [
        {"role": "system", "content": _COACH_SYSTEM_INSTRUCTION + _context_block(context)},
        *messages,
    ]


# ---------------------------------------------------------------------------
# Grounded answers: every number traces back to the Athlete's data.
# ---------------------------------------------------------------------------

_NUMBER = re.compile(r"\d+(?:\.\d+)?")
# "1. 先熱身" / "2、" / "3)" at the start of a line is list numbering, not a claim
_LIST_MARKER = re.compile(r"^(\s*)\d+[.、)](?=\s)", re.M)
_SENTENCE = re.compile(r"[^。！？!?\n]*[。！？!?\n]?")
STREAM_CHUNK_CHARS = 24


def _numbers(text_: str) -> list[str]:
    return _NUMBER.findall(_LIST_MARKER.sub(r"\1", text_))


def unfounded_numbers(answer: str, sources: list[str]) -> list[str]:
    """Numbers in the answer that no source has, allowing rounding: a source
    1.234 founds "1.2" and "1.23", never "1.3"."""
    known = [float(n) for source in sources for n in _numbers(source)]
    out: list[str] = []
    for token in _numbers(answer):
        places = len(token.split(".")[1]) if "." in token else 0
        if not any(round(k, places) == float(token) for k in known) and token not in out:
            out.append(token)
    return out


def _without_sentences_using(answer: str, numbers: list[str]) -> str:
    kept, removed = [], 0
    for sentence in _SENTENCE.findall(answer):
        if not sentence:
            continue
        if any(n in _numbers(sentence) for n in numbers):
            removed += 1
            continue
        kept.append(sentence)
    text_ = "".join(kept).strip()
    return f"{text_}\n\n（已移除 {removed} 句含有無法對應到你資料的數字的內容）".strip()


def grounded_coach_answer(
    messages: list[dict[str, str]], context: dict[str, Any] | None = None
) -> CoachAnswer:
    """The coach's answer, with every number traceable to the Athlete's data,
    the conversation, or the reviewed persona text.

    A number from nowhere -- a small model inventing "負荷比 1.2" for an
    Athlete with no load data -- gets the answer asked for once more, told
    which numbers it made up; if it still makes them up, the sentences
    carrying them are removed and the Athlete is told so."""
    sources = [_context_block(context), _COACH_SYSTEM_INSTRUCTION,
               *(str(m.get("content") or "") for m in messages)]
    answer = answer_as_coach(messages, context)
    if answer.is_fallback:
        return answer
    unfounded = unfounded_numbers(answer.text, sources)
    if not unfounded:
        return answer
    logger.info("coach_answer_unfounded_numbers provider=%s count=%d", answer.provider, len(unfounded))
    retry = answer_as_coach(
        [*messages, {"role": "assistant", "content": answer.text},
         {"role": "user", "content": f"（系統檢查）上一則回答用了資料裡沒有的數字：{'、'.join(unfounded)}。"
                                     "請重新回答，只能使用上面提供的數據裡的數字；沒有的數字就不要寫。"}],
        context,
    )
    if not retry.is_fallback:
        still = unfounded_numbers(retry.text, sources)
        if not still:
            return retry
        answer, unfounded = retry, still
    return replace(answer, text=_without_sentences_using(answer.text, unfounded))


def stream_grounded_coach_answer(
    messages: list[dict[str, str]], context: dict[str, Any] | None = None
) -> Iterator[str]:
    """The grounded answer in chunks; nothing at all when no model answered.
    Checked whole first: a number cannot be taken back once streamed."""
    answer = grounded_coach_answer(messages, context)
    if answer.is_fallback:
        return
    for start in range(0, len(answer.text), STREAM_CHUNK_CHARS):
        yield answer.text[start:start + STREAM_CHUNK_CHARS]


def ask_ai_health_coach(
    messages: list[dict[str, str]], context: dict[str, Any] | None = None
) -> str:
    """The coach's reply as plain text."""
    return answer_as_coach(messages, context).text


def stream_ai_health_coach(
    messages: list[dict[str, str]], context: dict[str, Any] | None = None
) -> Iterator[str]:
    """Stream token-by-token response from coach provider."""
    provider = configured_coach_provider()
    if not provider.is_configured():
        yield COACH_UNAVAILABLE_MESSAGE
        return

    try:
        yield from provider.stream(
            _build_coach_messages(messages, context), temperature=0.78
        )
    except Exception:
        yield COACH_UNAVAILABLE_MESSAGE


# ---------------------------------------------------------------------------
# Scenario proposals (REQ-AI-009): the model states facts, never a workout.
# ---------------------------------------------------------------------------

_SCENARIO_SYSTEM_PROMPT = personas.system_prompt("health_coach", "extract_facts", with_soul=False)

_SCENARIO_ALLOWED_KEYS = frozenset(
    {
        "local_date",
        "temperature_c",
        "humidity_pct",
        "available_minutes",
        "reported_body_part",
        "reported_severity_band",
        "label",
    }
)


def propose_scenario_override(
    messages: list[dict[str, str]], context: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    """Ask the model what facts the runner just stated."""
    provider = configured_coach_provider()
    if not provider.is_configured():
        return None

    today = (context or {}).get("local_date")
    transcript = "\n".join(
        f"{message.get('role')}: {message.get('content')}" for message in messages[-6:]
    )
    if today:
        transcript = f"(today is {today})\n{transcript}"

    try:
        raw = provider.complete(
            [
                {"role": "system", "content": _SCENARIO_SYSTEM_PROMPT},
                {"role": "user", "content": transcript},
            ],
            temperature=0.0,
            as_json=True,
        )
        emitted = json.loads(raw)
    except Exception as exc:
        logger.info(
            "scenario_proposal_unavailable provider=%s reason=%s",
            provider.name,
            type(exc).__name__,
        )
        return None

    if not isinstance(emitted, dict):
        return None
    return {key: value for key, value in emitted.items() if value is not None}


CoachAnswerSource = Literal["MODEL", "UNAVAILABLE", "NOT_CONFIGURED"]


@dataclass(frozen=True)
class CoachAnswer:
    """What the Athlete is shown, and where it came from."""

    text: str
    source: CoachAnswerSource
    provider: str | None = None
    detail: str | None = None

    @property
    def is_fallback(self) -> bool:
        return self.source != "MODEL"


@dataclass(frozen=True)
class ProviderStatus:
    """Whether *this process* can reach the coach provider right now."""

    configured: bool
    reachable: bool
    provider: str | None = None
    model: str | None = None
    detail: str | None = None
    privacy_mode: privacy_mode.PrivacyMode = "cloud"


@dataclass(frozen=True)
class CoachTurn:
    """One turn: what to say, and any facts the Athlete stated."""

    answer: CoachAnswer
    scenario_override: dict[str, Any] | None = None


def provider_status(timeout_seconds: float = 4.0) -> ProviderStatus:
    """Answer 'can this process reach the coach?' without asking a question."""
    status = _probe_provider(timeout_seconds)
    return replace(status, privacy_mode=privacy_mode.current())


def _probe_provider(timeout_seconds: float) -> ProviderStatus:
    provider = configured_coach_provider()
    if not provider.is_configured():
        return ProviderStatus(
            configured=False,
            reachable=False,
            provider=provider.name,
            detail=f"no API key configured for {provider.name}",
        )
    try:
        provider.check(timeout_seconds)
    except ProviderRefused as refusal:
        return ProviderStatus(
            configured=True,
            reachable=False,
            provider=provider.name,
            model=provider.model,
            detail=refusal.detail,
        )
    except Exception as exc:
        return ProviderStatus(
            configured=True,
            reachable=False,
            provider=provider.name,
            model=provider.model,
            detail=type(exc).__name__,
        )
    return ProviderStatus(
        configured=True, reachable=True, provider=provider.name, model=provider.model
    )


def answer_as_coach(
    messages: list[dict[str, str]], context: dict[str, Any] | None = None
) -> CoachAnswer:
    """The coach's reply, carrying whether a model actually produced it."""
    provider = configured_coach_provider()
    if not provider.is_configured():
        return CoachAnswer(
            text=COACH_UNAVAILABLE_MESSAGE,
            source="NOT_CONFIGURED",
            provider=provider.name,
            detail=f"no API key configured for {provider.name}",
        )

    try:
        text = provider.complete(
            _build_coach_messages(messages, context), temperature=0.78
        )
    except ProviderRefused as refusal:
        logger.warning(
            "coach_provider_rejected provider=%s model=%s detail=%s",
            provider.name,
            provider.model,
            refusal.detail,
        )
        return CoachAnswer(
            text=COACH_UNAVAILABLE_MESSAGE,
            source="UNAVAILABLE",
            provider=provider.name,
            detail=refusal.detail,
        )
    except Exception as exc:
        logger.warning(
            "coach_provider_unreachable provider=%s model=%s reason=%s",
            provider.name,
            provider.model,
            type(exc).__name__,
        )
        return CoachAnswer(
            text=COACH_UNAVAILABLE_MESSAGE,
            source="UNAVAILABLE",
            provider=provider.name,
            detail=type(exc).__name__,
        )

    if not text.strip():
        return CoachAnswer(
            text=COACH_UNAVAILABLE_MESSAGE,
            source="UNAVAILABLE",
            provider=provider.name,
            detail="empty completion",
        )
    return CoachAnswer(text=text, source="MODEL", provider=provider.name)


def coach_turn(
    messages: list[dict[str, str]],
    context: dict[str, Any] | None = None,
    *,
    local_date: str | None = None,
) -> CoachTurn:
    """Produce one grounded turn with at most one wasted provider timeout."""
    answer = grounded_coach_answer(messages, context)
    if answer.is_fallback:
        return CoachTurn(answer=answer)

    override = propose_scenario_override(
        messages, {"local_date": local_date} if local_date else None
    )
    return CoachTurn(answer=answer, scenario_override=override)


def stream_coach_answer(
    messages: list[dict[str, str]], context: dict[str, Any] | None = None
) -> Iterator[str]:
    """Stream only what the model actually produced."""
    provider = configured_coach_provider()
    if not provider.is_configured():
        return

    try:
        yield from provider.stream(
            _build_coach_messages(messages, context), temperature=0.78
        )
    except ProviderRefused as refusal:
        logger.warning(
            "coach_stream_rejected provider=%s model=%s detail=%s",
            provider.name,
            provider.model,
            refusal.detail,
        )
    except Exception as exc:
        logger.warning(
            "coach_stream_interrupted provider=%s model=%s reason=%s",
            provider.name,
            provider.model,
            type(exc).__name__,
        )


class LlmScenarioProposer:
    """Adapts the model to the Coach Proposal seam."""

    def __init__(self, local_date: Any = None) -> None:
        self._local_date = local_date

    def propose_override(self, messages, facts):
        return propose_scenario_override(
            [{"role": str(m.get("role")), "content": str(m.get("content"))} for m in messages],
            {"local_date": str(facts.local_date)},
        )

