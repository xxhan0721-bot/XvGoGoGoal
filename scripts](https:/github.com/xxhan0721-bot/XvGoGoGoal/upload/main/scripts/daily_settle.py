#!/usr/bin/env python3
"""Daily honest settlement (100 RMB/unit) + Sunday statistical parameter calibration."""
import datetime
import json
import os
import urllib.parse
import urllib.request

ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "").strip()
BJ_TZ = datetime.timezone(datetime.timedelta(hours=8))


def fetch_scores(sport_key: str):
    url = (f"https://api.the-odds-api.com/v4/sports/{urllib.parse.quote(sport_key)}/scores"
           f"?daysFrom=2&apiKey={urllib.parse.quote(ODDS_API_KEY)}")
    req = urllib.request.Request(url, headers={"User-Agent": "XvGoGoGoal-Cloud/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def settle_pick(market: str, odds: float, stake: float, h: int, a: int, ah_line: float, ou_line: float):
    if market == "pass" or odds <= 1.01:
        return "观望", 0
    if market == "home":
        return ("全赢", round(stake * (odds - 1))) if h > a else ("全输", -stake)
    if market == "draw":
        return ("全赢", round(stake * (odds - 1))) if h == a else ("全输", -stake)
    if market == "away":
        return ("全赢", round(stake * (odds - 1))) if a > h else ("全输", -stake)
    if market == "btts_yes":
        return ("全赢", round(stake * (odds - 1))) if (h > 0 and a > 0) else ("全输", -stake)
    if market == "btts_no":
        return ("全赢", round(stake * (odds - 1))) if (h == 0 or a == 0) else ("全输", -stake)

    # 5-state AH / O-U
    if market in ("ah_home", "ah_away"):
        diff = (h - a) + ah_line if market == "ah_home" else (a - h) - ah_line
    elif market == "over":
        diff = (h + a) - ou_line
    elif market == "under":
        diff = ou_line - (h + a)
    else:
        return "观望", 0

    if diff >= 0.5 - 1e-9:
        return "全赢", round(stake * (odds - 1))
    if abs(diff - 0.25) < 1e-6:
        return "赢半", round(stake * (odds - 1) / 2.0)
    if abs(diff) < 1e-6:
        return "走水", 0
    if abs(diff + 0.25) < 1e-6:
        return "输半", -round(stake / 2.0)
    return "全输", -stake


def run_weekly_calibration(ledger: list, cal: dict, today_str: str):
    """Only adjust league avgGoals when >= 8 non-noise samples show systematic residual >= 0.35 goals."""
    changed = []
    for lg_code, cfg in cal["leagues"].items():
        rows = [r for r in ledger if r.get("leagueKey") == lg_code and not r.get("noise") and r.get("actualGoals") is not None and r.get("predXg")]
        # Deduplicate by match+date
        seen = {}
        for r in rows:
            seen[(r.get("date"), r.get("match"))] = r
        uniq = list(seen.values())
        if len(uniq) < 8:
            continue
        mean_res = sum(float(r["actualGoals"]) - float(r["predXg"]) for r in uniq) / len(uniq)
        if abs(mean_res) >= 0.35:
            old_g = float(cfg["avgGoals"])
            new_g = round(old_g + mean_res * 0.25, 2)  # 25% damped update to avoid overfitting
            cfg["avgGoals"] = new_g
            changed.append(f"{lg_code}: avgGoals {old_g}->{new_g} (n={len(uniq)}, 残差{mean_res:+.2f})")
    if changed:
        parts = str(cal.get("version", "1.3.0")).split(".")
        cal["version"] = f"{parts[0]}.{parts[1]}.{int(parts[2]) + 1}" if len(parts) == 3 and parts[2].isdigit() else "1.3.1"
        cal["lastCalibrated"] = today_str
        cal.setdefault("history", []).insert(0, {"date": today_str, "note": "周度自动校准：" + "；".join(changed)})
        with open("calibration.json", "w", encoding="utf-8") as f:
            json.dump(cal, f, ensure_ascii=False, indent=2)
        print("完成周度参数校准：", changed)


def main():
    if not ODDS_API_KEY:
        raise SystemExit("缺少 ODDS_API_KEY 环境变量。")

    with open("daily_picks.json", "r", encoding="utf-8") as f:
        picks = json.load(f)
    with open("ledger.json", "r", encoding="utf-8") as f:
        ledger = json.load(f)
    with open("calibration.json", "r", encoding="utf-8") as f:
        cal = json.load(f)

    existing_ids = {r["id"] for r in ledger}
    score_cache = {}
    added = 0

    for m in picks.get("matches", []):
        sk = m.get("sportKey")
        if not sk:
            continue
        if sk not in score_cache:
            try:
                score_cache[sk] = fetch_scores(sk)
            except Exception as e:
                print(f"[WARN] scores {sk}: {e}")
                score_cache[sk] = []
        ev = next((x for x in score_cache[sk] if x.get("completed") and (
            x.get("id") == m.get("eventId") or
            (m.get("homeEn", "").lower() in x.get("home_team", "").lower())
        )), None)
        if not ev or not ev.get("scores"):
            continue
        s_h = next((int(s["score"]) for s in ev["scores"] if s["name"] == ev["home_team"]), None)
        s_a = next((int(s["score"]) for s in ev["scores"] if s["name"] == ev["away_team"]), None)
        if s_h is None or s_a is None:
            continue

        stake = 50 if m.get("circuitBreaker") else 100
        mp = m.get("mainPick") or {}
        row_id = f"auto_{m['id']}_main"
        if row_id not in existing_ids and mp.get("market") and mp.get("market") != "pass":
            st, pnl = settle_pick(mp["market"], float(mp.get("odds", 1.0)), stake, s_h, s_a,
                                  float(m.get("ahLine", 0)), float(m.get("ouLine", 2.5)))
            ledger.insert(0, {
                "id": row_id,
                "date": picks.get("date"),
                "league": m.get("leagueLabel", m.get("league")),
                "leagueKey": m.get("league"),
                "match": f"{m['home']} vs {m['away']}",
                "pickType": "主推(熔断半仓)" if stake == 50 else "主推",
                "score": f"{s_h}-{s_a}",
                "actualGoals": s_h + s_a,
                "predXg": round(float(m["homeXg"]) + float(m["awayXg"]), 2),
                "pick": mp["label"],
                "odds": float(mp.get("odds", 1.0)),
                "status": st,
                "pnl": int(pnl),
                "noise": False
            })
            existing_ids.add(row_id)
            added += 1

    if added > 0:
        with open("ledger.json", "w", encoding="utf-8") as f:
            json.dump(ledger, f, ensure_ascii=False, indent=2)
        print(f"已自动诚实结算 {added} 笔并写入 ledger.json")

    now_bj = datetime.datetime.now(datetime.timezone.utc).astimezone(BJ_TZ)
    if now_bj.weekday() == 6:  # Sunday
        run_weekly_calibration(ledger, cal, now_bj.strftime("%Y-%m-%d"))


if __name__ == "__main__":
    main()
