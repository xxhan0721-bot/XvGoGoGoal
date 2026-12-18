#!/usr/bin/env python3
"""Daily automated match selection: The Odds API + Gemini Search xG + Dixon-Coles Python Engine."""
import datetime
import json
import os
import urllib.parse
import urllib.request
from football_engine import price_match

ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
BJ_TZ = datetime.timezone(datetime.timedelta(hours=8))


def http_get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "XvGoGoGoal-Cloud/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_upcoming_matches(cal: dict, now_utc: datetime.datetime):
    window_end = now_utc + datetime.timedelta(hours=28)
    candidates = []
    pref_bms = ["pinnacle", "betfair_ex_eu", "onexbet", "unibet_eu", "marathonbet", "betmgm"]
    for lg_code, cfg in cal["leagues"].items():
        sk = cfg.get("sportKey")
        if not sk:
            continue
        rg = "au" if lg_code == "A_LEAGUE" else "eu"
        url = (f"https://api.the-odds-api.com/v4/sports/{urllib.parse.quote(sk)}/odds"
               f"?regions={rg}&markets=h2h,spreads,totals&oddsFormat=decimal&apiKey={urllib.parse.quote(ODDS_API_KEY)}")
        try:
            events = http_get_json(url)
        except Exception as e:
            print(f"[WARN] {sk}: {e}")
            continue
        for ev in events:
            ct = datetime.datetime.fromisoformat(ev["commence_time"].replace("Z", "+00:00"))
            if not (now_utc + datetime.timedelta(minutes=20) <= ct <= window_end):
                continue
            bms = sorted(ev.get("bookmakers", []),
                         key=lambda b: pref_bms.index(b["key"]) if b["key"] in pref_bms else 99)
            o1x2, ah_line, ah_odds, ou_line, ou_odds = None, 0.0, None, 2.5, None
            for bm in bms:
                for mk in bm.get("markets", []):
                    if mk["key"] == "h2h" and not o1x2:
                        o_h = next((o["price"] for o in mk["outcomes"] if o["name"] == ev["home_team"]), None)
                        o_a = next((o["price"] for o in mk["outcomes"] if o["name"] == ev["away_team"]), None)
                        o_d = next((o["price"] for o in mk["outcomes"] if o["name"].lower() == "draw"), None)
                        if o_h and o_d and o_a:
                            o1x2 = [o_h, o_d, o_a]
                    elif mk["key"] == "spreads" and not ah_odds:
                        s_h = next((o for o in mk["outcomes"] if o["name"] == ev["home_team"]), None)
                        s_a = next((o for o in mk["outcomes"] if o["name"] == ev["away_team"]), None)
                        if s_h and s_a and "point" in s_h:
                            ah_line = float(s_h["point"])
                            ah_odds = [float(s_h["price"]), float(s_a["price"])]
                    elif mk["key"] == "totals" and not ou_odds:
                        t_o = next((o for o in mk["outcomes"] if o["name"].lower() == "over"), None)
                        t_u = next((o for o in mk["outcomes"] if o["name"].lower() == "under"), None)
                        if t_o and t_u and "point" in t_o:
                            ou_line = float(t_o["point"])
                            ou_odds = [float(t_o["price"]), float(t_u["price"])]
            if o1x2 and ou_odds:
                bj_dt = ct.astimezone(BJ_TZ)
                candidates.append({
                    "eventId": ev["id"],
                    "league": lg_code,
                    "leagueLabel": cfg["label"],
                    "sportKey": sk,
                    "kickoff": bj_dt.strftime("%m-%d %H:%M 北京时间"),
                    "homeEn": ev["home_team"],
                    "awayEn": ev["away_team"],
                    "odds1x2": o1x2,
                    "ahLine": ah_line,
                    "ahOdds": ah_odds or [1.90, 1.90],
                    "ouLine": ou_line,
                    "ouOdds": ou_odds,
                })
    return candidates[:10]


def estimate_xg_with_gemini(candidates: list) -> dict:
    """Use Gemini 2.5 Flash with Google Search grounding to get Chinese names, form, congestion, and honest xG."""
    prompt = (
        "你是量化足球分析师。请结合最新伤停、近期主客场攻防数据与赛程密集体能情况，为以下即将开球的比赛给出客观保守的预期进球(homeXg, awayXg)、中文队名、球场、赛程疲态标签(normal/symmetric/home_fatigued/away_fatigued)和一句60字以内中文简评。\n"
        "严格仅返回合法 JSON 数组，不要包含 Markdown 代码块或额外文字，每项字段："
        '{"eventId":"...","home":"中文主队","away":"中文客队","venue":"球场","homeXg":1.45,"awayXg":1.10,"congestion":"normal","summary":"..."}'
        "\n比赛列表：\n" + json.dumps([
            {"eventId": c["eventId"], "league": c["leagueLabel"], "homeEn": c["homeEn"], "awayEn": c["awayEn"], "kickoff": c["kickoff"]}
            for c in candidates
        ], ensure_ascii=False)
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={urllib.parse.quote(GEMINI_API_KEY)}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.2}
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
    s = text.find("[")
    e = text.rfind("]")
    arr = json.loads(text[s:e+1])
    return {item["eventId"]: item for item in arr if "eventId" in item}


def main():
    if not ODDS_API_KEY or not GEMINI_API_KEY:
        raise SystemExit("缺少 ODDS_API_KEY 或 GEMINI_API_KEY 环境变量，请在 GitHub Repo Secrets 中配置。")

    with open("calibration.json", "r", encoding="utf-8") as f:
        cal = json.load(f)

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_bj = now_utc.astimezone(BJ_TZ)
    is_weekend = now_bj.weekday() in (5, 6)
    target_n = 4 if is_weekend else 2

    cands = fetch_upcoming_matches(cal, now_utc)
    if not cands:
        print("未来28小时内未检索到目标联赛比赛，保持现有 daily_picks.json。")
        return

    ai_map = estimate_xg_with_gemini(cands)
    priced = []
    for c in cands:
        ai = ai_map.get(c["eventId"])
        if not ai:
            continue
        m = {
            "id": f"{now_bj.strftime('%Y%m%d')}_{c['eventId'][:8]}",
            "eventId": c["eventId"],
            "league": c["league"],
            "leagueLabel": c["leagueLabel"],
            "kickoff": c["kickoff"],
            "venue": ai.get("venue", ""),
            "home": ai.get("home", c["homeEn"]),
            "away": ai.get("away", c["awayEn"]),
            "homeEn": c["homeEn"],
            "awayEn": c["awayEn"],
            "sportKey": c["sportKey"],
            "homeXg": round(float(ai["homeXg"]), 2),
            "awayXg": round(float(ai["awayXg"]), 2),
            "congestion": ai.get("congestion", "normal"),
            "odds1x2": c["odds1x2"],
            "ahLine": c["ahLine"],
            "ahOdds": c["ahOdds"],
            "ouLine": c["ouLine"],
            "ouOdds": c["ouOdds"],
            "bttsOdds": [1.80, 1.95],
            "lastRefreshed": now_bj.strftime("%H:%M"),
            "oddsDeltaNote": "云端自动拉取 Pinnacle/主流实时盘口",
            "summary": ai.get("summary", "")
        }
        priced.append(price_match(m, cal))

    # Prefer non-breaker positive-EV picks first, then highest EV
    priced.sort(key=lambda x: (not x["circuitBreaker"], x.get("bestEv", -1.0)), reverse=True)
    selected = priced[:target_n]
    for m in selected:
        m.pop("bestEv", None)

    out = {
        "date": now_bj.strftime("%Y-%m-%d"),
        "cadence": f"{'周末加码' if is_weekend else '工作日精选'} ({len(selected)}场)",
        "generatedAt": now_bj.strftime("%Y-%m-%d %H:%M 北京时间"),
        "matches": selected
    }
    with open("daily_picks.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"已自动生成 {len(selected)} 场精选并写入 daily_picks.json")


if __name__ == "__main__":
    main()
