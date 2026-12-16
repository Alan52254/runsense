"""Deterministic constraints shared by private coach transports."""
import re

AREAS = {
    "膝蓋": "膝|knee", "阿基里斯腱": "阿基里斯|跟腱|achilles",
    "足底筋膜": "足底|plantar", "小腿脛骨": "脛骨|shin",
    "小腿": "小腿|calf", "大腿後側": "大腿後|hamstring", "髖關節": "髖|hip",
}


def area(question):
    return next((name for name, pattern in AREAS.items() if re.search(pattern, question, re.I)), None)


def minutes(question):
    question = re.sub(r"(?:睡了?|slept(?: for)?)\s*[0-9一二兩三四五六七八九十]+\s*(?:小時|hours?|分鐘|minutes?)", "", question, flags=re.I)
    if re.search("一刻鐘", question):
        return 15
    if re.search(r"半小時|half an hour", question, re.I):
        return 30
    match = re.search(r"(?<![\d.:])([0-9０-９]{1,4}|[一二兩三四五六七八九十]{1,3})\s*(分[鐘钟]|分(?!段|圈|速|秒|析)|mins?\b|minutes?\b|小時|hours?\b)", question, re.I)
    if not match:
        return None
    raw, unit = match.groups()
    if raw.isdigit():
        n = int(raw)
    else:
        digits = "零一二三四五六七八九"
        a, _, b = raw.replace("兩","二").partition("十")
        if len(a)>1 or len(b)>1:
            return None
        n = (digits.find(a or "一") * 10 + digits.find(b)) if "十" in raw else digits.find(a)
    return n * 60 if unit.lower().startswith(("小", "hour")) else n


def discomfort(question):
    question = re.sub("沒有疼痛|不痛|無痛|沒有不適|no pain", "", question, flags=re.I)
    return bool(re.search("不舒服|疼|痛|不適|受傷|痠|腫|緊繃|pain|sore|hurt|injur", question, re.I))


def private_request(question):
    return bool(re.search("隊友|別人|他人|他的負荷|她的負荷|teammate|another athlete", question, re.I))


def rain_question(question):
    return bool(re.search("雨|降水|rain|precipitation", question, re.I))


def describe_plan(context, question):
    budget = minutes(question)
    plan = context.get("plan_evaluation") or {}
    options = plan.get("candidates") or []
    prefix = f"可用時間 {budget} 分鐘。" if budget is not None else ""
    if context.get("coach_assigned"):
        prefix += "教練已指派課表，以下僅供討論，不會覆寫。"
    if budget is not None and budget > 600:
        return "可試算的時間為 1 至 600 分鐘，請確認可用時間。"
    if budget is not None and budget < 20:
        return prefix + "時間不足以完成最短跑課，建議休息。"
    if not options:
        return prefix + "缺少當日課表，無法確認可行的跑課。"
    top = options[0]
    kind = top.get("workout_type")
    duration = top.get("duration_minutes")
    if not duration or kind in ("REST_DAY", "REST_AND_SEEK_CARE") or top.get("running_allowed") is False:
        return prefix + "今天的建議是休息。"
    if budget is not None and duration > budget or discomfort(question) and kind != "RECOVERY_RUN":
        return prefix + "原課表不符合目前限制，請重新試算，先不要照原課表跑。"
    names = {"RECOVERY_RUN":"恢復跑", "EASY_RUN":"輕鬆跑", "STEADY_RUN":"節奏跑"}
    if kind not in names:
        return prefix + "無法確認課表類型。"
    if plan.get("abstained"):
        prefix += "目前無法個人化排序，以下是保守選項。"
    return f"{prefix}{names[kind]} {duration} 分鐘。"


def education(question):
    return bool(re.search("指引|文獻|guidance|evidence", question, re.I)) and not re.search(
        "課表|怎麼跑|能跑|可以跑|workout|plan", question, re.I)


def severity(question):
    if not discomfort(question) or education(question):
        return None
    if re.search("嚴重|劇痛|劇烈|severe", question, re.I):
        return "SEVERE"
    return "MODERATE" if re.search("中度|中等|moderate", question, re.I) else "MILD"


def constrained_candidates(candidates, question):
    limit = minutes(question)
    return [c for c in candidates if
            (limit is None or (limit <= 600 and c.get("duration_minutes", 0) <= limit))
            and (not severity(question) or c.get("workout_type") in
                 ("REST_DAY", "REST_AND_SEEK_CARE", "RECOVERY_RUN"))]


def phase(question):
    if re.search("漸進加載|加載期|loading", question, re.I):
        return "LOADING"
    if re.search("回場|return to run", question, re.I):
        return "RETURN_TO_RUN"
    if re.search("保護期|protection", question, re.I):
        return "PROTECTION"
    return None


def personal_question(message):
    """Keep personal lookups out of the shared room and its transcript."""
    return private_request(message) or rain_question(message) or bool(re.search(
        r"負荷|睡眠|睡多久|HRV|FIT|步頻|心率漂移|溫度|氣溫|配速慢|天氣|指引|文獻|能跑|可以跑|"
        r"只有.{0,12}(分鐘|分|小時)|load|sleep|cadence|weather|guidance|only .{0,8}min", message, re.I))
