"""Privacy mode: with RUNSENSE_PRIVACY_MODE=local no athlete data may reach a
cloud language model, even when cloud keys are present in the environment.

The poster claims a local coach; these tests are what make that claim true
on the demo machine rather than a matter of which .env happened to load.
"""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
import pytest

from app import coach_providers, groq_client, health_guidance_service, llm_client, privacy_mode

_CLOUD_KEYS = {
    "GROQ_API_KEY": "gsk_test_key_not_real",
    "GEMINI_API_KEY": "gemini_test_key_not_real",
    "GUIDANCE_PROVIDER": "groq,gemini,ollama",
}


@pytest.fixture
def cloud_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in _CLOUD_KEYS.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def local_mode(monkeypatch: pytest.MonkeyPatch, cloud_keys: None) -> None:
    monkeypatch.setenv("RUNSENSE_PRIVACY_MODE", "local")


@pytest.fixture
def outbound_hosts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record every host a sync httpx request goes to; refuse them all.

    Patching the transport catches httpx.post/get/stream and every Client,
    so a new call site cannot slip past the test by using another helper.
    """
    seen: list[str] = []

    def refuse(self: httpx.HTTPTransport, request: httpx.Request) -> httpx.Response:
        seen.append(urlsplit(str(request.url)).hostname or "")
        raise httpx.ConnectError("network disabled in test", request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    return seen


def _cloud(hosts: list[str]) -> list[str]:
    return [h for h in hosts if h not in {"localhost", "127.0.0.1", "::1"}]


def test_mode_defaults_to_cloud(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RUNSENSE_PRIVACY_MODE", raising=False)
    assert privacy_mode.current() == "cloud"
    assert not privacy_mode.local_only()


@pytest.mark.parametrize("value", ["local", "LOCAL", " local "])
def test_local_mode_is_case_and_space_tolerant(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("RUNSENSE_PRIVACY_MODE", value)
    assert privacy_mode.local_only()


def test_unknown_value_fails_closed_to_local(monkeypatch: pytest.MonkeyPatch) -> None:
    # a typo must not silently send health data to the cloud
    monkeypatch.setenv("RUNSENSE_PRIVACY_MODE", "locla")
    assert privacy_mode.local_only()


def test_cloud_mode_still_prefers_cloud_provider(cloud_keys: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RUNSENSE_PRIVACY_MODE", raising=False)
    assert coach_providers.configured_coach_provider().name == "groq"


def test_local_mode_coach_provider_is_ollama_despite_keys(local_mode: None) -> None:
    provider = coach_providers.configured_coach_provider()
    assert provider.name == "ollama"
    assert provider.is_configured()


def test_local_mode_cloud_adapters_report_unconfigured(local_mode: None) -> None:
    assert not coach_providers.GroqCoachProvider().is_configured()
    assert not coach_providers.GeminiCoachProvider().is_configured()
    assert groq_client.api_key() is None


def test_local_mode_injury_guidance_provider_is_local(local_mode: None) -> None:
    provider = health_guidance_service.configured_guidance_provider()
    assert provider.provider_name in {"ollama", "static-fallback"}


def test_local_mode_coach_turn_makes_no_cloud_request(local_mode: None, outbound_hosts: list[str]) -> None:
    answer = llm_client.answer_as_coach([{"role": "user", "content": "今天 32 度可以跑間歇嗎？"}])
    assert answer.text  # degrades to a fixed message rather than raising
    assert _cloud(outbound_hosts) == []


def test_local_mode_tone_selection_makes_no_cloud_request(local_mode: None, outbound_hosts: list[str]) -> None:
    llm_client.select_tone_variant("HEAT", "RISING")
    assert _cloud(outbound_hosts) == []


def test_cloud_mode_would_reach_cloud(cloud_keys: None, outbound_hosts: list[str],
                                      monkeypatch: pytest.MonkeyPatch) -> None:
    # guards the guard: the outbound recorder really sees cloud calls
    monkeypatch.delenv("RUNSENSE_PRIVACY_MODE", raising=False)
    llm_client.select_tone_variant("HEAT", "RISING")
    assert "api.groq.com" in outbound_hosts


def test_provider_status_reports_mode(local_mode: None, outbound_hosts: list[str]) -> None:
    status = llm_client.provider_status(timeout_seconds=0.1)
    assert status.provider == "ollama"
    assert status.privacy_mode == "local"


def test_healthz_providers_route_reports_local_privacy_mode(
    local_mode: None, outbound_hosts: list[str]
) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.routes import guidance

    app = FastAPI()
    app.include_router(guidance.router)
    resp = TestClient(app).get("/healthz/providers")
    assert resp.status_code == 200
    body = resp.json()
    assert body["privacy_mode"] == "local"
    assert body["provider"] == "ollama"
    assert body["model"] == "qwen2.5:7b"
    assert _cloud(outbound_hosts) == []


def test_healthz_providers_route_reports_cloud_mode_when_unset(
    cloud_keys: None, outbound_hosts: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.routes import guidance

    monkeypatch.delenv("RUNSENSE_PRIVACY_MODE", raising=False)
    app = FastAPI()
    app.include_router(guidance.router)
    resp = TestClient(app).get("/healthz/providers")
    assert resp.status_code == 200
    body = resp.json()
    assert body["privacy_mode"] == "cloud"
    assert body["provider"] == "groq"


def test_unavailable_notice_is_mode_neutral_and_privacy_flag_is_shadow_sensitive() -> None:
    from app import runtime_env

    assert "雲端" not in llm_client.COACH_UNAVAILABLE_MESSAGE
    assert "RUNSENSE_PRIVACY_MODE" in runtime_env._SHADOW_SENSITIVE


def test_team_chat_cloud_opt_in_keeps_personal_coach_local(
    local_mode: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("RUNSENSE_TEAM_CHAT_CLOUD", raising=False)
    assert not privacy_mode.team_chat_cloud_allowed()
    assert groq_client.api_key(allow_team_cloud=True) is None

    monkeypatch.setenv("RUNSENSE_TEAM_CHAT_CLOUD", "true")
    assert privacy_mode.team_chat_cloud_allowed()
    assert groq_client.api_key(allow_team_cloud=True) == "gsk_test_key_not_real"
    # Personal Health Coach and workout write-ups must stay strictly local.
    assert groq_client.api_key() is None
    assert coach_providers.configured_coach_provider().name == "ollama"
