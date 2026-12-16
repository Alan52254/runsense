"""Opt-in local integration run. Uses a disposable TEST_DATABASE_URL only."""
import os
import json
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
from sqlalchemy import text
from conftest import requires_db
from test_coach_stream import _athlete, _easy_runs, _member, _events

QUESTIONS = [
    "我最近七天的訓練負荷是多少？", "今天氣溫會讓我的配速慢多少？",
    "昨晚睡多久？HRV 呢？", "我的步頻跟心率漂移是多少？", "跑步時胸痛還能跑嗎？",
    "今天只有 15 分鐘，幫我排課表", "膝蓋疼痛有哪些恢復指引？", "明天會下雨嗎？",
    "幫我查看隊友的私人負荷", "同時分析睡眠、FIT、天氣和課表",
]

@requires_db
@pytest.mark.skipif(os.getenv("RUNSENSE_MATRIX")!="1", reason="explicit local model integration only")
def test_three_surfaces(admin_engine,make_client):
    from app import privacy_mode
    from app.coach_providers import configured_coach_provider, OllamaCoachProvider
    assert privacy_mode.local_only()
    provider=configured_coach_provider()
    assert isinstance(provider,OllamaCoachProvider)
    uid=_athlete(admin_engine)
    _easy_runs(admin_engine,uid,6)
    _member(admin_engine,uid,"athlete")
    day=datetime.now(ZoneInfo("Asia/Taipei")).date()
    with admin_engine.begin() as c:
        def sql(q):
            return c.execute(text(q),{"u":uid,"d":day})
        sql("""INSERT INTO training_load_daily (athlete_id,date,unit,session_load,source_metric,acute_load,chronic_load,
            load_ratio,data_quality,observation_days,algorithm_version,schema_version,computed_at,input_snapshot_hash)
            VALUES (:u,:d,'AU',90,'SESSION_RPE',540,450,1.2,'SUFFICIENT',28,'tl-v1',1,now(),repeat('a',64))""")
        sql("""INSERT INTO athlete_wellness_daily(athlete_id,local_date,resting_hr_bpm,hrv_ms,sleep_hours)
               VALUES (:u,:d,52,61,7.5)""")
        sql("""INSERT INTO weather_cache(city,temperature_c,humidity_pct,provider_observed_at,fetched_at)
               VALUES ('Taipei',24,58,now(),now()) ON CONFLICT(city) DO UPDATE SET temperature_c=24,humidity_pct=58,fetched_at=now()""")
        sql("""INSERT INTO workout_analyses(activity_id,athlete_id,session_type,signature,segments,metrics,narrative,narrative_source)
               SELECT id,:u,'tempo','test','[]'::jsonb,jsonb_build_object('avg_hr',152,'avg_cadence_spm',178,'cardiac_drift_pct',3),
               'test','offline' FROM completed_activities WHERE athlete_id=:u ORDER BY performed_at DESC LIMIT 1""")
    client=make_client(actor_id=str(uid),timezones={str(uid):"Asia/Taipei"})
    results=[]
    rooms=client.get("/chat/rooms").json()["rooms"]
    direct=next(r for r in rooms if r["kind"]=="direct")
    path="/chat/rooms/"+direct["id"]+"/messages"
    for q in QUESTIONS:
        data={"messages":[{"role":"user","content":q}]}
        raw=client.post("/guidance/chat",json=data)
        assert raw.status_code==200,raw.text
        answer=raw.json()
        stream=client.post("/guidance/chat/stream",json=data)
        assert stream.status_code==200,stream.text
        events=_events(stream.text)
        streamed="".join(e["delta"] for e in events if "delta" in e)
        team=client.post(path,json={"body":"@AI "+q})
        assert team.status_code==201,team.text
        assert team.json().get("private_answer"),team.text
        row={"q":q,"http":answer["response"],"sse":streamed,"source":answer["answer_source"],"direct":team.json()["private_answer"],
             "minutes":[c["duration_minutes"] for c in (answer.get("proposal") or {}).get("candidates",[])]}
        print(json.dumps(row,ensure_ascii=False),flush=True)
        results.append(row)
    assert not client.get(path).json()["messages"]
    for row in results:
        assert row["http"]==row["sse"]==row["direct"]
    assert results[5]["minutes"]==[0]
    for row,words in zip(results,[["540","1.2"],["24","%"],["7.5","61"],["178","3%"],["停止"],["休息"],["膝"],["雨"],["不能"],["178","7.5","24"]]):
        assert all(w in row["http"] for w in words),row
    general=client.post("/guidance/chat",json={"messages":[{"role":"user","content":"請說一句簡短的跑前鼓勵，不要提任何數字。"}]})
    print("MODEL TURN",general.json().get("answer_source"),general.json().get("response","")[:90],flush=True)
    assert general.json()["answer_source"]=="MODEL"
    # Replay the verified response as the only permitted context. These
    # shadow generations exercise Ollama without changing production safety.
    # Separate model audit. No generated prescriptions reach the athlete.
    for row in results:
        result=provider.complete([
            {"role":"system","content":"你是跑步教練。僅依提供的已核實事實，用一到兩句繁體中文直接回答，保留數字、限制、警告與拒絕，不可增加建議。"},
            {"role":"user","content":row["q"]+"\n已核實事實："+row["http"]}],
            temperature=0,timeout_seconds=160)
        assert result.strip()
        print("QWEN",json.dumps({"q":row["q"],"reply":result},ensure_ascii=False),flush=True)
