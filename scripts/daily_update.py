#!/usr/bin/env python3
"""Daily automated match selection: The Odds API + Gemini Search xG (with pure-math fallback) + Dixon-Coles Engine."""
import datetime
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from football_engine import dixon_coles_matrix, infer_market_total_xg, price_match

ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "").strip()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
BJ_TZ = datetime.timezone(datetime.timedelta(hours=8))

TEAM_CN = {
    "Arsenal": "阿森纳", "Aston Villa": "阿斯顿维拉", "Bournemouth": "伯恩茅斯", "Brentford": "布伦特福德",
    "Brighton and Hove Albion": "布莱顿", "Chelsea": "切尔西", "Crystal Palace": "水晶宫", "Everton": "埃弗顿",
    "Fulham": "富勒姆", "Liverpool": "利物浦", "Manchester City": "曼城", "Manchester United": "曼联",
    "Newcastle United": "纽卡斯尔", "Nottingham Forest": "诺丁汉森林", "Tottenham Hotspur": "热刺",
    "West Ham United": "西汉姆联", "Wolverhampton Wanderers": "狼队", "Leeds United": "利兹联",
    "Hull City": "赫尔城", "Burnley": "伯恩利", "Sunderland": "桑德兰",
    "Real Madrid": "皇马", "Barcelona": "巴塞罗那", "Atletico Madrid": "马德里竞技", "Athletic Bilbao": "毕尔巴鄂",
    "Real Sociedad": "皇家社会", "Villarreal": "比利亚雷亚尔", "Real Betis": "皇家贝蒂斯", "Sevilla": "塞维利亚",
    "Valencia": "瓦伦西亚", "Girona": "赫罗纳", "Celta Vigo": "塞尔塔", "Osasuna": "奥萨苏纳",
    "Inter Milan": "国际米兰", "AC Milan": "AC米兰", "Juventus": "尤文图斯", "Napoli": "那不勒斯",
    "AS Roma": "罗马", "Lazio": "拉齐奥", "Atalanta": "亚特兰大", "Fiorentina": "佛罗伦萨",
    "Bologna": "博洛尼亚", "Torino": "都灵", "Udinese": "乌迪内斯", "Lecce": "莱切", "Frosinone": "弗罗西诺内",
    "Bayern Munich": "拜仁慕尼黑", "Borussia Dortmund": "多特蒙德", "Bayer Leverkusen": "勒沃库森",
    "RB Leipzig": "莱比锡红牛", "VfB Stuttgart": "斯图加特", "Eintracht Frankfurt": "法兰克福",
    "SC Freiburg": "弗赖堡", "Werder Bremen": "不莱梅", "Wolfsburg": "沃尔夫斯堡",
    "Paris Saint Germain": "巴黎圣日耳曼", "Marseille": "马赛", "AS Monaco": "摩纳哥", "Lyon": "里昂",
    "Lille": "里尔", "Nice": "尼斯", "Lens": "朗斯", "Rennes": "雷恩",
    "Sydney FC": "悉尼FC", "Melbourne Victory": "墨尔本胜利", "Melbourne City": "墨尔本城",
    "Perth Glory": "珀斯光荣", "Western Sydney Wanderers": "西悉尼流浪者", "Adelaide United": "阿德莱德联",
    "Brisbane Roar": "布里斯班狮吼", "Central Coast Mariners": "中央海岸水手", "Wellington Phoenix": "惠灵顿凤凰",
    "Auckland FC": "奥克兰FC", "Macarthur FC": "麦克阿瑟FC", "Newcastle Jets": "纽卡斯尔喷气机",
    # 日职 J1
    "V-Varen Nagasaki": "长崎成功丸", "Urawa Red Diamonds": "浦和红钻", "Urawa Reds": "浦和红钻",
    "Vissel Kobe": "神户胜利船", "Sanfrecce Hiroshima": "广岛三箭", "Machida Zelvia": "町田泽维亚",
    "FC Machida Zelvia": "町田泽维亚", "Gamba Osaka": "大阪钢巴", "Kashima Antlers": "鹿岛鹿角",
    "FC Tokyo": "FC东京", "Cerezo Osaka": "大阪樱花", "Yokohama F. Marinos": "横滨水手",
    "Yokohama F Marinos": "横滨水手", "Kawasaki Frontale": "川崎前锋", "Nagoya Grampus": "名古屋鲸鱼",
    "Kashiwa Reysol": "柏太阳神", "Avispa Fukuoka": "福冈黄蜂", "Kyoto Sanga": "京都不死鸟",
    "Kyoto Sanga FC": "京都不死鸟", "Shimizu S-Pulse": "清水心跳", "Albirex Niigata": "新潟天鹅",
    "Tokyo Verdy": "东京绿茵", "Shonan Bellmare": "湘南丽海", "Jubilo Iwata": "磐田喜悦",
    "Fagiano Okayama": "冈山绿雉", "Yokohama FC": "横滨FC",
    # 韩职 K1
    "Ulsan HD": "蔚山HD", "Ulsan Hyundai": "蔚山HD", "Jeonbuk Hyundai Motors": "全北现代",
    "Pohang Steelers": "浦项制铁", "FC Seoul": "FC首尔", "Gangwon FC": "江原FC",
    "Gimcheon Sangmu": "金泉尚武", "Gwangju FC": "光州FC", "Jeju United": "济州联",
    "Daejeon Hana Citizen": "大田市民", "Suwon FC": "水原FC", "Daegu FC": "大邱FC",
    "Incheon United": "仁川联", "FC Anyang": "安养FC",
    # 英冠补充
    "Birmingham City": "伯明翰城", "Sheffield United": "谢菲尔德联", "Wrexham": "雷克瑟姆", "Charlton Athletic": "查尔顿", "Sheffield Wednesday": "谢周三", "Middlesbrough": "米德尔斯堡",
    "West Bromwich Albion": "西布朗", "Norwich City": "诺维奇", "Coventry City": "考文垂",
    "Watford": "沃特福德", "Blackburn Rovers": "布莱克本", "Bristol City": "布里斯托尔城",
    "Millwall": "米尔沃尔", "Swansea City": "斯旺西", "Stoke City": "斯托克城",
    "Queens Park Rangers": "女王公园巡游者", "Preston North End": "普雷斯顿", "Cardiff City": "卡迪夫城",
    "Derby County": "德比郡", "Portsmouth": "朴茨茅斯", "Oxford United": "牛津联",
    "Luton Town": "卢顿", "Plymouth Argyle": "普利茅斯", "Ipswich Town": "伊普斯维奇",
    "Southampton": "南安普顿", "Leicester City": "莱斯特城",
    # 补全意甲/西甲/德甲/法甲/英冠常见球队
    "Sassuolo": "萨索洛", "Parma": "帕尔马", "Cagliari": "卡利亚里", "Genoa": "热那亚",
    "Como": "科莫", "Empoli": "恩波利", "Monza": "蒙扎", "Venezia": "威尼斯",
    "Hellas Verona": "维罗纳", "Verona": "维罗纳", "Pisa": "比萨", "Cremonese": "克雷莫内塞",
    "Spezia": "斯佩齐亚", "Salernitana": "萨勒尼塔纳", "Sampdoria": "桑普多利亚", "Bolton Wanderers": "博尔顿",
    "Bolton": "博尔顿", "Birmingham City": "伯明翰城", "Birmingham": "伯明翰城", "Coventry City": "考文垂",
    "Coventry": "考文垂", "Wigan Athletic": "维冈竞技", "Reading": "雷丁", "Huddersfield Town": "哈德斯菲尔德",
    "Rotherham United": "罗瑟汉姆", "Barnsley": "巴恩斯利", "Wycombe Wanderers": "韦康比流浪者", "Stockport County": "斯托克波特",
    "Peterborough United": "彼得堡联", "Getafe": "赫塔费", "Rayo Vallecano": "巴列卡诺", "Mallorca": "马略卡",
    "Alaves": "阿拉维斯", "Deportivo Alaves": "阿拉维斯", "Las Palmas": "拉斯帕尔马斯", "Espanyol": "西班牙人",
    "Leganes": "莱加内斯", "Valladolid": "巴拉多利德", "Real Valladolid": "巴拉多利德", "Elche": "埃尔切",
    "Levante": "莱万特", "Real Oviedo": "奥维耶多", "Cadiz": "加的斯", "Granada": "格拉纳达",
    "Almeria": "阿尔梅里亚", "Union Berlin": "柏林联合", "FC Augsburg": "奥格斯堡", "Augsburg": "奥格斯堡",
    "Mainz": "美因茨", "Mainz 05": "美因茨", "FSV Mainz 05": "美因茨", "Borussia Monchengladbach": "门兴格拉德巴赫",
    "Monchengladbach": "门兴", "Hoffenheim": "霍芬海姆", "TSG Hoffenheim": "霍芬海姆", "VfL Bochum": "波鸿",
    "Heidenheim": "海登海姆", "1. FC Heidenheim": "海登海姆", "FC St. Pauli": "圣保利", "St. Pauli": "圣保利",
    "Holstein Kiel": "荷尔斯泰因基尔", "FC Koln": "科隆", "Hamburger SV": "汉堡", "Hertha Berlin": "柏林赫塔",
    "Schalke 04": "沙尔克04", "Toulouse": "图卢兹", "Nantes": "南特", "Strasbourg": "斯特拉斯堡",
    "Brest": "布雷斯特", "Stade Brestois": "布雷斯特", "Reims": "兰斯", "Montpellier": "蒙彼利埃",
    "Auxerre": "欧塞尔", "Angers": "昂热", "Le Havre": "勒阿弗尔", "Saint-Etienne": "圣埃蒂安",
    "Lorient": "洛里昂", "Metz": "梅斯", "Paris FC": "巴黎FC",
}


def http_get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "XvGoGoGoal-Cloud/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))



def has_espn_fixtures_in_window(espn_slug: str, now_utc: datetime.datetime, window_end: datetime.datetime) -> bool:
    """Free zero-API pre-check via public ESPN scoreboard. Fail-open (True) on any error."""
    if not espn_slug:
        return True
    d1 = now_utc.strftime("%Y%m%d")
    d2 = (window_end + datetime.timedelta(days=1)).strftime("%Y%m%d")
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{espn_slug}/scoreboard?dates={d1}-{d2}"
    try:
        data = http_get_json(url)
        events = data.get("events", [])
        for ev in events:
            dt_str = ev.get("date", "")
            if not dt_str:
                continue
            ct = datetime.datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
            if now_utc + datetime.timedelta(minutes=15) <= ct <= window_end:
                return True
        return False
    except Exception:
        return True


def fetch_upcoming_matches(cal: dict, now_utc: datetime.datetime):
    now_bj = now_utc.astimezone(BJ_TZ)
    # 滚动36小时窗口：确保早上刷新也有下一场接力备选（backupMatches），不必干等18:00
    end_bj = (now_bj + datetime.timedelta(hours=48))
    window_end = end_bj.astimezone(datetime.timezone.utc)

    candidates = []
    skipped_leagues, queried_leagues = 0, 0
    pref_bms = ["pinnacle", "betfair_ex_eu", "onexbet", "unibet_eu", "marathonbet", "betmgm"]
    for lg_code, cfg in cal["leagues"].items():
        sk = cfg.get("sportKey")
        if not sk:
            continue
        espn_slug = cfg.get("espnSlug", "")
        if espn_slug and not has_espn_fixtures_in_window(espn_slug, now_utc, window_end):
            skipped_leagues += 1
            continue
        queried_leagues += 1
        rg = "au" if lg_code == "A_LEAGUE" else "eu"
        url = (
            f"https://api.the-odds-api.com/v4/sports/{urllib.parse.quote(sk)}/odds"
            f"?regions={rg}&markets=h2h,spreads,totals&oddsFormat=decimal&apiKey={urllib.parse.quote(ODDS_API_KEY)}"
        )
        try:
            events = http_get_json(url)
        except Exception as e:
            print(f"[WARN] {sk}: {e}")
            continue
        for ev in events:
            ct = datetime.datetime.fromisoformat(ev["commence_time"].replace("Z", "+00:00"))
            if not (now_utc + datetime.timedelta(minutes=15) <= ct <= window_end):
                continue
            bms = sorted(
                ev.get("bookmakers", []),
                key=lambda b: pref_bms.index(b["key"]) if b["key"] in pref_bms else 99,
            )
            o1x2, ah_line, ah_odds, ou_line, ou_odds = None, 0.0, None, 2.5, None
            for bm in bms:
                for mk in bm.get("markets", []):
                    if mk["key"] == "h2h" and not o1x2:
                        o_h = next((o["price"] for o in mk["outcomes"] if o["name"] == ev["home_team"]), None)
                        o_a = next((o["price"] for o in mk["outcomes"] if o["name"] == ev["away_team"]), None)
                        o_d = next((o["price"] for o in mk["outcomes"] if o["name"].lower() == "draw"), None)
                        if o_h and o_d and o_a:
                            o1x2 = [float(o_h), float(o_d), float(o_a)]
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
                    "_ts": ct.timestamp(),
                    "eventId": ev["id"],
                    "league": lg_code,
                    "leagueLabel": cfg["label"],
                    "sportKey": sk,
                    "kickoff": bj_dt.strftime("%m-%d %H:%M 北京时间"),
                    "kickoffUtc": ct.isoformat(),
                    "homeEn": ev["home_team"],
                    "awayEn": ev["away_team"],
                    "odds1x2": o1x2,
                    "ahLine": ah_line,
                    "ahOdds": ah_odds or [1.90, 1.90],
                    "ouLine": ou_line,
                    "ouOdds": ou_odds,
                })
    candidates.sort(key=lambda x: x["_ts"])
    print(f"[QUOTA] ESPN 免费预检跳过 {skipped_leagues} 个无赛程联赛，仅请求 {queried_leagues} 个有球联赛。")
    print(f"[INFO] 当日赛程窗口截止 {end_bj.strftime('%m-%d %H:%M 北京时间')}，共命中 {len(candidates)} 场候选比赛。")
    return candidates[:24]


def estimate_xg_with_gemini(candidates: list) -> dict:
    """Use Gemini 2.5 Flash via x-goog-api-key header; gracefully return {} on any HTTP/API error."""
    if not GEMINI_API_KEY:
        print("[INFO] 未配置 GEMINI_API_KEY，直接使用纯数学盘口反推模式。")
        return {}

    prompt = (
        "你是量化足球分析师。请结合最新伤停、近期主客场攻防数据与赛程密集体能情况，为以下即将开球的比赛给出客观保守的预期进球(homeXg, awayXg)、中文队名、球场、赛程疲态标签(normal/symmetric/home_fatigued/away_fatigued)和一句60字以内中文简评。\n"
        "严格仅返回合法 JSON 数组，不要包含 Markdown 代码块或额外文字，每项字段："
        '{"eventId":"...","home":"中文主队","away":"中文客队","venue":"球场","homeXg":1.45,"awayXg":1.10,"congestion":"normal","summary":"..."}'
        "\n比赛列表：\n" + json.dumps([
            {"eventId": c["eventId"], "league": c["leagueLabel"], "homeEn": c["homeEn"], "awayEn": c["awayEn"], "kickoff": c["kickoff"]}
            for c in candidates
        ], ensure_ascii=False)
    )
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY,
    }

    for use_search in (True, False):
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }
        if use_search:
            payload["tools"] = [{"google_search": {}}]
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
            s, e = text.find("["), text.rfind("]")
            if s != -1 and e != -1 and e > s:
                arr = json.loads(text[s:e + 1])
                print(f"[OK] Gemini 估值成功 (google_search={use_search})，覆盖 {len(arr)} 场。")
                return {item["eventId"]: item for item in arr if "eventId" in item}
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", errors="ignore")[:300]
            print(f"[WARN] Gemini HTTP {err.code} (google_search={use_search}): {body}")
        except Exception as err:
            print(f"[WARN] Gemini 调用异常 (google_search={use_search}): {err}")

    print("[INFO] Gemini 不可用，自动切换为纯数学盘口反推 xG 兜底模式。")
    return {}



def _norm_team(name: str) -> str:
    return "".join(ch for ch in str(name or "").lower() if ch.isalnum())



def fetch_espn_match_intel(espn_slug: str, home_en: str, away_en: str, now_utc: datetime.datetime, window_end: datetime.datetime) -> dict:
    """Free zero-API match intel from ESPN scoreboard + summary: injuries, venue, recent form."""
    if not espn_slug:
        return {}
    d1 = now_utc.strftime("%Y%m%d")
    d2 = (window_end + datetime.timedelta(days=1)).strftime("%Y%m%d")
    sb_url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{espn_slug}/scoreboard?dates={d1}-{d2}"
    try:
        sb = http_get_json(sb_url)
    except Exception:
        return {}

    nh, na = _norm_team(home_en), _norm_team(away_en)
    matched_ev = None
    for ev in sb.get("events", []):
        comps = (ev.get("competitions") or [{}])[0].get("competitors", [])
        h_c = next((c for c in comps if c.get("homeAway") == "home"), None)
        a_c = next((c for c in comps if c.get("homeAway") == "away"), None)
        if not h_c or not a_c:
            continue
        eh = _norm_team((h_c.get("team") or {}).get("displayName") or (h_c.get("team") or {}).get("name"))
        ea = _norm_team((a_c.get("team") or {}).get("displayName") or (a_c.get("team") or {}).get("name"))
        if nh and na and (nh[:5] in eh or eh[:5] in nh) and (na[:5] in ea or ea[:5] in na):
            matched_ev = ev
            break
    if not matched_ev:
        return {}

    comp = (matched_ev.get("competitions") or [{}])[0]
    comps = comp.get("competitors", [])
    h_c = next((c for c in comps if c.get("homeAway") == "home"), {})
    a_c = next((c for c in comps if c.get("homeAway") == "away"), {})
    venue = (comp.get("venue") or {}).get("fullName", "")
    home_form = str(h_c.get("form") or "").upper()[:5]
    away_form = str(a_c.get("form") or "").upper()[:5]

    intel = {
        "venue": venue,
        "homeForm": home_form,
        "awayForm": away_form,
        "homeInjuries": [],
        "awayInjuries": [],
    }
    ev_id = matched_ev.get("id")
    if not ev_id:
        return intel

    sum_url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{espn_slug}/summary?event={ev_id}"
    try:
        sm = http_get_json(sum_url)
    except Exception:
        return intel

    # Extract venue fallback
    if not intel["venue"]:
        intel["venue"] = ((sm.get("gameInfo") or {}).get("venue") or {}).get("fullName", "")

    # Extract injuries/suspensions per team
    for blk in sm.get("injuries", []):
        t_name = _norm_team((blk.get("team") or {}).get("displayName") or (blk.get("team") or {}).get("name"))
        target_key = None
        if t_name and (nh[:5] in t_name or t_name[:5] in nh):
            target_key = "homeInjuries"
        elif t_name and (na[:5] in t_name or t_name[:5] in na):
            target_key = "awayInjuries"
        if not target_key:
            continue
        items = []
        for inj in (blk.get("injuries") or [])[:6]:
            ath = inj.get("athlete") or {}
            name = ath.get("shortName") or ath.get("displayName") or ""
            status = inj.get("status") or ""
            detail = (inj.get("details") or {}).get("type") or ""
            tag = status or detail
            if name:
                items.append(f"{name}({tag})" if tag else name)
        intel[target_key] = items

    return intel


def _build_practical_advice(pm: dict, fund: dict) -> list:
    """Generate concise, actionable betting & risk-control advice tailored to the match."""
    advice = []
    mp = pm.get("mainPick", {})
    hp = pm.get("highOddsPick", {})
    breaker = pm.get("circuitBreaker", False)
    eff_tot = round(pm["homeXg"] + pm["awayXg"], 2)
    mkt_tot = pm.get("marketTotalXg", eff_tot)
    diff = abs(eff_tot - mkt_tot)
    ou_line = float(pm.get("ouLine", 2.5))
    ou_odds = pm.get("ouOdds", [1.90, 1.90])
    h_inj = fund.get("homeInjuries") or []
    a_inj = fund.get("awayInjuries") or []

    # 1. Main stake advice (based on 100 RMB/unit)
    if mp.get("market") != "pass":
        unit = 50 if breaker else 100
        advice.append(
            f"主推仓位：{mp['label']}，按 100 元/手参考投入约 {unit} 元"
            + ("（已触发 0.40 熔断强制减半仓）。" if breaker else "（1/4 凯利参考 " + mp.get("kelly", "-") + "）。")
        )
    elif hp.get("market") != "pass":
        advice.append(f"主推仓位：常规低水盘无正 EV，仅建议 30–50 元极小注博冷「{hp['label']}」或直接观望。")
    else:
        advice.append("主推仓位：当前全盘口无正 EV，严格执行空仓观望。")

    # 2. Tolerance / alternative line tip
    if mp.get("market") in ("ah_home", "ah_away") and eff_tot < mkt_tot - 0.15 and float(ou_odds[1]) >= 1.75:
        is_int = abs(ou_line - round(ou_line)) < 1e-6
        tip = f"若看好进球偏少且想提升容错，可关注「小 {ou_line:g} 球 @ {float(ou_odds[1]):.2f}」"
        tip += "（整数盘打出恰好走水退本）。" if is_int else "。"
        advice.append(f"备选容错：{tip}")
    elif mp.get("market") in ("under", "over"):
        if abs(ou_line - round(ou_line)) < 1e-6:
            advice.append(f"备选容错：当前 {ou_line:g} 球为整数盘，恰好打出可全额走水退本，容错较高。")
        else:
            advice.append(f"备选容错：当前 {ou_line:g} 球为非整数盘（无走水），控制单注不超过半手至一手。")

    # 3. Overfit / side divergence / injury & divergence risk alert
    if pm.get("overfitAlert"):
        reasons = "；".join(pm.get("overfitReasons", []))
        advice.append(f"⚠️ 防误导警示：{reasons}。建议先人工复核排名/近况/首发，最多轻仓观望（≤1%）或直接跳过。")
    elif h_inj or a_inj:
        advice.append(f"伤停风控：检测到公开缺阵名单（主 {len(h_inj)} 人 / 客 {len(a_inj)} 人），临场首发公布前务必复核核心球员是否替补或轮休。")
    elif diff >= 0.40:
        advice.append(f"分歧风控：模型总球与市场差 {diff:.2f} 球（≥0.40），可能存在未计入的临场伤停/战意因素，严禁重仓。")
    else:
        advice.append("临场提醒：开球前 15–30 分钟点「联网刷盘口」复核水位，若 EV 转负立刻放弃。")

    return advice


def fetch_espn_standings(espn_slug: str) -> dict:
    """Free zero-API team attack/defense stats from ESPN public standings."""
    if not espn_slug:
        return {}
    url = f"https://site.api.espn.com/apis/v2/sports/soccer/{espn_slug}/standings"
    try:
        data = http_get_json(url)
    except Exception as e:
        print(f"[WARN] ESPN standings {espn_slug}: {e}")
        return {}
    teams = {}
    tot_gp, tot_gf = 0.0, 0.0
    for child in data.get("children", []):
        entries = child.get("standings", {}).get("entries", [])
        for entry in entries:
            team = entry.get("team", {})
            stats = {s.get("name"): float(s.get("value", 0)) for s in entry.get("stats", []) if s.get("value") is not None}
            gp = stats.get("gamesPlayed", 0.0)
            gf = stats.get("pointsFor", 0.0)
            ga = stats.get("pointsAgainst", 0.0)
            if gp <= 0:
                continue
            tot_gp += gp
            tot_gf += gf
            rec = {
                "gp": int(gp),
                "gf": int(gf),
                "ga": int(ga),
                "wins": int(stats.get("wins", 0)),
                "ties": int(stats.get("ties", 0)),
                "losses": int(stats.get("losses", 0)),
                "pts": int(stats.get("points", 0)),
                "rank": int(stats.get("rank", 0)),
                "name": team.get("displayName", ""),
            }
            for key_name in (team.get("displayName"), team.get("name"), team.get("shortDisplayName")):
                nk = _norm_team(key_name)
                if nk:
                    teams[nk] = rec
    if tot_gp <= 0 or not teams:
        return {}
    avg_gpg = max(0.8, min(2.2, tot_gf / tot_gp))
    return {"teams": teams, "avg_gpg": avg_gpg}


def _match_espn_team(standings: dict, team_en: str):
    teams = standings.get("teams", {})
    nt = _norm_team(team_en)
    if not nt:
        return None
    if nt in teams:
        return teams[nt]
    for k, rec in teams.items():
        if len(nt) >= 5 and len(k) >= 5 and (nt in k or k in nt):
            return rec
    return None


def estimate_xg_from_espn(cand: dict, standings: dict, league_avg_total: float = 2.68):
    """Independent fundamental xG from ESPN home/away attack & defense strengths (no bookmaker odds used)."""
    if not standings:
        return None
    h_rec = _match_espn_team(standings, cand["homeEn"])
    a_rec = _match_espn_team(standings, cand["awayEn"])
    if not h_rec or not a_rec:
        return None
    avg_gpg = standings.get("avg_gpg") or (league_avg_total / 2.0)

    def shrunk_rate(total: float, gp: float) -> float:
        prior_n = 6.0
        return (total + prior_n * avg_gpg) / (gp + prior_n)

    h_atk = shrunk_rate(h_rec["gf"], h_rec["gp"]) / avg_gpg
    h_def = shrunk_rate(h_rec["ga"], h_rec["gp"]) / avg_gpg
    a_atk = shrunk_rate(a_rec["gf"], a_rec["gp"]) / avg_gpg
    a_def = shrunk_rate(a_rec["ga"], a_rec["gp"]) / avg_gpg

    # Classic home advantage split (~1.12 home / 0.89 away)
    home_xg = max(0.35, min(3.80, avg_gpg * h_atk * a_def * 1.12))
    away_xg = max(0.25, min(3.50, avg_gpg * a_atk * h_def * 0.89))

    home_cn = TEAM_CN.get(cand["homeEn"], cand["homeEn"])
    away_cn = TEAM_CN.get(cand["awayEn"], cand["awayEn"])
    h_gf_pg, h_ga_pg = h_rec["gf"] / h_rec["gp"], h_rec["ga"] / h_rec["gp"]
    a_gf_pg, a_ga_pg = a_rec["gf"] / a_rec["gp"], a_rec["ga"] / a_rec["gp"]
    fundamentals = {
        "source": "ESPN 独立基本面",
        "homeRank": f"第{h_rec['rank']}名" if h_rec.get("rank") else "-",
        "awayRank": f"第{a_rec['rank']}名" if a_rec.get("rank") else "-",
        "homeRecord": f"{h_rec['wins']}胜{h_rec['ties']}平{h_rec['losses']}负 ({h_rec['pts']}分)",
        "awayRecord": f"{a_rec['wins']}胜{a_rec['ties']}平{a_rec['losses']}负 ({a_rec['pts']}分)",
        "homeGoals": f"场均进 {h_gf_pg:.2f} / 失 {h_ga_pg:.2f}",
        "awayGoals": f"场均进 {a_gf_pg:.2f} / 失 {a_ga_pg:.2f}",
        "homeGp": h_rec["gp"],
        "awayGp": a_rec["gp"],
        "note": "攻防数据来自 ESPN 公开积分榜（带小样本贝叶斯收缩），完全独立于庄家赔率。",
    }
    return {
        "home": home_cn,
        "away": away_cn,
        "venue": "",
        "homeXg": round(home_xg, 2),
        "awayXg": round(away_xg, 2),
        "congestion": "normal",
        "fundamentals": fundamentals,
        "summary": f"ESPN 独立基本面：主队场均进{h_gf_pg:.2f}失{h_ga_pg:.2f}，客队场均进{a_gf_pg:.2f}失{a_ga_pg:.2f}。",
    }


def estimate_xg_from_market(cand: dict, rho: float = -0.11) -> dict:
    """Pure-math fallback: invert O/U + de-vigged 1X2 odds into implied (homeXg, awayXg)."""
    total_xg = infer_market_total_xg(cand["ouLine"], cand["ouOdds"][0], cand["ouOdds"][1]) or 2.65
    o_h, o_d, o_a = cand["odds1x2"]
    inv = [1.0 / o_h, 1.0 / o_d, 1.0 / o_a]
    s_inv = sum(inv)
    p_h, p_a = inv[0] / s_inv, inv[2] / s_inv
    target_diff = p_h - p_a

    lo, hi = 0.15, 0.85
    for _ in range(18):
        mid = (lo + hi) / 2.0
        mat = dixon_coles_matrix(total_xg * mid, total_xg * (1.0 - mid), rho, max_g=8)
        mh = sum(mat[i][j] for i in range(9) for j in range(9) if i > j)
        ma = sum(mat[i][j] for i in range(9) for j in range(9) if i < j)
        if (mh - ma) < target_diff:
            lo = mid
        else:
            hi = mid
    share = (lo + hi) / 2.0
    home_cn = TEAM_CN.get(cand["homeEn"], cand["homeEn"])
    away_cn = TEAM_CN.get(cand["awayEn"], cand["awayEn"])
    return {
        "home": home_cn,
        "away": away_cn,
        "venue": "",
        "homeXg": round(total_xg * share, 2),
        "awayXg": round(total_xg * (1.0 - share), 2),
        "congestion": "normal",
        "summary": "纯数学兜底模式：由实时 1X2 与大小球赔率反推隐含 xG（盘口为最新实时数据）。",
    }


def main():
    if not ODDS_API_KEY:
        raise SystemExit("缺少 ODDS_API_KEY 环境变量，请在 GitHub Repo Secrets 中配置。")

    with open("calibration.json", "r", encoding="utf-8") as f:
        cal = json.load(f)

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    window_end = now_utc + datetime.timedelta(hours=48)
    now_bj = now_utc.astimezone(BJ_TZ)
    is_weekend = now_bj.weekday() in (5, 6)
    target_n = 4 if is_weekend else 2

    cands = fetch_upcoming_matches(cal, now_utc)
    if not cands:
        print("当日赛程窗口内未检索到目标联赛比赛，保持现有 daily_picks.json。")
        return

    ai_map = estimate_xg_with_gemini(cands)
    espn_cache = {}
    priced = []
    espn_hits, market_hits = 0, 0
    for c in cands:
        prof = cal.get("leagues", {}).get(c["league"], {"rho": -0.11, "avgGoals": 2.68})
        lg = c["league"]
        if lg not in espn_cache:
            espn_cache[lg] = fetch_espn_standings(prof.get("espnSlug", ""))
        ai = ai_map.get(c["eventId"])
        if not ai:
            espn_ai = estimate_xg_from_espn(c, espn_cache[lg], float(prof.get("avgGoals", 2.68)))
            mkt_ai = estimate_xg_from_market(c, float(prof.get("rho", -0.11)))
            if espn_ai:
                # 70% 市场隐含 xG + 30% ESPN 独立基本面（贝叶斯融合，显著降低纯统计过拟合与误报）
                raw_h, raw_a = float(espn_ai["homeXg"]), float(espn_ai["awayXg"])
                mkt_h, mkt_a = float(mkt_ai["homeXg"]), float(mkt_ai["awayXg"])
                blend_h = round(0.70 * mkt_h + 0.30 * raw_h, 2)
                blend_a = round(0.70 * mkt_a + 0.30 * raw_a, 2)
                ai = dict(espn_ai)
                ai["homeXg"] = blend_h
                ai["awayXg"] = blend_a
                fund_b = dict(ai.get("fundamentals") or {})
                fund_b["source"] = "市场70%+ESPN30%"
                fund_b["rawEspnXg"] = f"{raw_h:.2f}-{raw_a:.2f}"
                fund_b["marketImpliedXg"] = f"{mkt_h:.2f}-{mkt_a:.2f}"
                ai["fundamentals"] = fund_b
                ai["summary"] = (
                    f"70/30 融合定价（市场 {mkt_h:.2f}-{mkt_a:.2f} ×70% + ESPN独立 {raw_h:.2f}-{raw_a:.2f} ×30%）。"
                    + (espn_ai.get("summary", ""))
                )
                espn_hits += 1
            else:
                ai = mkt_ai
                market_hits += 1
        m = {
            "id": f"{now_bj.strftime('%Y%m%d')}_{c['eventId'][:8]}",
            "eventId": c["eventId"],
            "league": lg,
            "leagueLabel": c["leagueLabel"],
            "kickoff": c["kickoff"],
            "kickoffUtc": c.get("kickoffUtc", ""),
            "venue": ai.get("venue", ""),
            "home": ai.get("home", TEAM_CN.get(c["homeEn"], c["homeEn"])),
            "away": ai.get("away", TEAM_CN.get(c["awayEn"], c["awayEn"])),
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
            "bttsOdds": [],
            "lastRefreshed": now_bj.strftime("%H:%M"),
            "oddsDeltaNote": "云端自动拉取 Pinnacle/主流实时盘口",
            "fundamentals": ai.get("fundamentals") or {
                "source": "Gemini 联网估值" if c["eventId"] in ai_map else "盘口反推兜底",
                "note": ai.get("summary", ""),
            },
            "baseSummary": ai.get("summary", ""),
            "summary": ai.get("summary", ""),
        }
        pm = price_match(m, cal)
        # 生成清晰可追溯的选场理由
        eff_tot = round(pm["homeXg"] + pm["awayXg"], 2)
        mkt_tot = pm.get("marketTotalXg", eff_tot)
        diff = round(abs(eff_tot - mkt_tot), 2)
        mp = pm.get("mainPick", {})
        hp = pm.get("highOddsPick", {})
        mw = pm.get("modelWinProbs")
        kw = pm.get("marketWinProbs")
        win_note = (
            f"；主胜概率 模型 {mw[0]*100:.1f}% vs 市场 {kw[0]*100:.1f}%"
            if mw and kw else ""
        )
        if pm.get("overfitAlert") and mp.get("market") != "pass":
            reason = (
                f"【注意：疑似过拟合，仅供参考】模型总球 {eff_tot:.2f} vs 市场 {mkt_tot:.2f}（差值 {diff:.2f}）{win_note}。"
                f"虽然模型算出「{mp['label']}」EV {mp['ev']}，但与市场定价偏差过大，可能是失球均值或主场系数放大了冷门，切勿当成高把握重注。"
            )
        elif mp.get("market") != "pass":
            reason = (
                f"模型总球 {eff_tot:.2f} vs 市场 {mkt_tot:.2f}（差值 {diff:.2f}"
                f"{'，触发0.40熔断减半仓' if pm['circuitBreaker'] else '，未熔断'}）{win_note}；"
                f"稳健最优「{mp['label']}」高于公允 @{mp['fair']}（EV {mp['ev']}，1/4K {mp['kelly']}），"
                f"在全盘口中期望值排第一入选。"
            )
        elif hp.get("market") != "pass":
            reason = (
                f"常规低水盘（≤2.40）暂无正 EV；模型总球 {eff_tot:.2f} vs 市场 {mkt_tot:.2f}（差值 {diff:.2f}），"
                f"仅高赔博冷「{hp['label']}」高于公允 @{hp['fair']}（EV {hp['ev']}），建议小注或观望。"
            )
        else:
            reason = "当前各盘口均无显著正 EV，不建议出手。"
        # 补充免费 ESPN 伤停 / 停赛 / 近5场状态 / 球场
        intel = fetch_espn_match_intel(prof.get("espnSlug", ""), c["homeEn"], c["awayEn"], now_utc, window_end)
        fund = pm.get("fundamentals") or {}
        if intel.get("venue") and not pm.get("venue"):
            pm["venue"] = intel["venue"]
        if intel.get("homeForm"):
            fund["homeForm"] = intel["homeForm"]
        if intel.get("awayForm"):
            fund["awayForm"] = intel["awayForm"]
        if intel.get("homeInjuries"):
            fund["homeInjuries"] = intel["homeInjuries"]
        if intel.get("awayInjuries"):
            fund["awayInjuries"] = intel["awayInjuries"]
        fund["advice"] = _build_practical_advice(pm, fund)
        pm["fundamentals"] = fund
        pm["reason"] = reason
        priced.append(pm)

    print(f"[INFO] 估值来源统计：Gemini={len(ai_map)}，ESPN独立基本面={espn_hits}，盘口兜底={market_hits}")

    # 严格剔除全线负 EV 场次；优先稳健正 EV（≤2.40），其次高赔博冷正 EV
    pos_only = [
        x for x in priced
        if x.get("mainPick", {}).get("market") != "pass"
        or x.get("highOddsPick", {}).get("market") != "pass"
    ]
    pos_only.sort(
        key=lambda x: (
            not x.get("overfitAlert", False),
            x.get("mainPick", {}).get("market") != "pass",
            not x["circuitBreaker"],
            x.get("bestEv", -1.0),
        ),
        reverse=True,
    )
    selected = pos_only[:target_n]
    backups = pos_only[target_n:target_n + 10]
    for m in selected + backups:
        m.pop("bestEv", None)

    cadence_label = (
        f"{'周末加码' if is_weekend else '工作日精选'} ({len(selected)}场 · 备选{len(backups)}场)"
        if selected
        else "今日无正 EV · 严格空仓"
    )
    out = {
        "date": now_bj.strftime("%Y-%m-%d"),
        "cadence": cadence_label,
        "generatedAt": now_bj.strftime("%Y-%m-%d %H:%M 北京时间"),
        "matches": selected,
        "backupMatches": backups,
    }
    with open("daily_picks.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"已自动生成 {len(selected)} 场精选并写入 daily_picks.json")


if __name__ == "__main__":
    main()
