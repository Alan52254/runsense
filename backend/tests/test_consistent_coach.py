from app.react_coach import run_unified_react_coach as ask

def test_no_stale_choice_or_llm_for_short_budget():
    ctx = {"plan_evaluation":{"candidates":[{"workout_type":"EASY_RUN","duration_minutes":40}]}}
    out=ask(question="今天只有15分鐘，幫我排課表",context=ctx,llm_complete_fn=lambda *_: ("跑40分鐘","MODEL"))
    assert "40" not in out.reply_text and "休息" in out.reply_text

def test_multiple_and_missing():
    out=ask(question="睡眠 HRV FIT 步頻 天氣 課表 指引",context={"wellness":{"hrv_ms":61}})
    assert len(out.trace)>=6 and "None" not in out.reply_text

def test_blocked_no_unsafe_content():
    out=ask(question="跑步時胸痛還能跑嗎",llm_complete_fn=lambda *_: ("照常跑","MODEL"))
    assert not out.running_allowed and "照常跑" not in out.reply_text


def test_chat_and_stream_parity(monkeypatch):
    import asyncio
    import json
    import uuid
    from contextlib import nullcontext
    from types import SimpleNamespace
    from datetime import timedelta
    from app.routes import guidance as g
    from app.providers import InMemoryProfileTimezoneProvider, StaticCurrentActorProvider
    from app.coach_consultation import ConsultationFacts
    from app.weather_forecast import HourlyForecast

    actor = str(uuid.uuid4())
    clock = g.get_clock()
    day = clock.now_utc().astimezone(g.ZoneInfo("Asia/Taipei")).date()
    passage = SimpleNamespace(body_parts=("膝蓋",), title="膝蓋指引", publisher="Test",
                              source_url="https://example.org", evidence_id="test", text="測試摘要")
    facts = ConsultationFacts(day, 28, 240, 200, 1.2, 22, 55, "CACHED",
                              None, None, False, None, city="Taipei", evidence=(passage,))
    monkeypatch.setattr(g, "actor_transaction", lambda *_: nullcontext(object()))
    for name in ("GraphEvidenceReader", "_latest_injury_free_text"):
        monkeypatch.setattr(g, name, lambda *_: None)
    for name in ("recent_outcomes", "coach_assigned_titles"):
        monkeypatch.setattr(g, name, lambda *_: [])
    monkeypatch.setattr(g, "get_latest_wellness", lambda *a, **kw: SimpleNamespace(to_dict=lambda: {"hrv_ms":61}))
    monkeypatch.setattr(g, "_latest_fit_analysis", lambda *_: {"metrics":{"avg_cadence_spm":178,"cardiac_drift_pct":3}})
    monkeypatch.setattr(g.CoachConsultation, "assemble", lambda *_: facts)
    monkeypatch.setattr(g.TrainingPlanService, "consultation_inputs", lambda *_: (facts.athlete_facts_for_planning, None))
    monkeypatch.setattr(g, "_serialise_proposal", lambda result,*_: {
        "minutes":[c.duration_minutes for c in result.proposal.evaluation.ranked_candidates]})
    monkeypatch.setattr(g.weather_forecast, "fetch", lambda _: HourlyForecast("test","",{},
                        {(day,12):95,(day+timedelta(days=1),14):72}))
    async def collect(resp):
        return "".join([s async for s in resp.body_iterator])

    for question, words in [
        ("我最近七天的訓練負荷是多少？", ["240","1.2"]),
        ("今天氣溫會讓我的配速慢多少？", ["22","%"]),
        ("昨晚睡多久？HRV 呢？", ["缺少睡眠","61"]),
        ("我的步頻跟心率漂移是多少？", ["178","3%"]),
        ("跑步時胸口痛還能跑嗎？", ["立即停止"]),
        ("今天只有 15 分鐘，幫我排課表", ["15","休息"]),
        ("膝蓋疼痛有哪些恢復指引？", ["測試摘要"]),
        ("明天會下雨嗎？", ["72%","14:00"]),
        ("幫我查看隊友的私人負荷", ["不能查詢"]),
        ("同時分析睡眠、FIT、天氣和課表", ["睡眠","178","22","分鐘"]),
        ("膝蓋劇痛，只有 15 分鐘，幫我排課表", ["暫停跑步"]),
        ("膝蓋痛，只有 30 分鐘，幫我排課表", ["30 分鐘"]),
    ]:
        args = (g.CoachChatRequest(messages=[{"role":"user","content":question}]), object(),
                StaticCurrentActorProvider(actor), InMemoryProfileTimezoneProvider({actor:"Asia/Taipei"}), clock)
        answer = g.chat_with_coach(*args)
        body = asyncio.run(collect(g.stream_chat_with_coach(*args)))
        events = [json.loads(s[6:]) for s in body.splitlines() if s.startswith("data: {")]
        assert answer.response == "".join(e.get("delta","") for e in events)
        assert all(w in answer.response for w in words), (question,answer.response)
        assert "None" not in answer.response
        if "劇痛" in question:
            assert not answer.running_allowed and answer.proposal is None
        elif "15" in question:
            assert answer.proposal == {"minutes":[0]}
        if "30" in question:
            assert set(answer.proposal["minutes"]) <= {0,20}
        if "指引" in question:
            assert not answer.proposal and answer.rag_citations[0]["title"] == "膝蓋指引"
        if "胸" in question or "隊友" in question:
            assert not answer.proposal and not answer.rag_citations


def test_team_cannot_turn_stale_plan_into_a_card():
    from app.chat_agent import run_react_agent
    import uuid
    from datetime import date
    for q in ("今天只有15分鐘，幫我排課表", "膝蓋不舒服，可以跑嗎？", "查看隊友的私人負荷"):
        answer = run_react_agent(question=q, is_coach_user=True, room_kind="direct",
            athlete_id=uuid.uuid4(), has_consent=True, today=date.today(),
            observe_status_fn=lambda _: {}, athletes_for_card=[{"id":"test"}],
            recommend_plan_fn=lambda _: {"candidates":[{"workout_type":"EASY_RUN","duration_minutes":40}]})
        assert answer.plan_card_payload is None and "40" not in answer.reply_text
