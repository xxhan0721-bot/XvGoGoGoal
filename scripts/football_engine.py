#!/usr/bin/env python3
"""Pure-Python Dixon-Coles quantitative football pricing engine for XvGoGoGoal Cloud."""
import math
from typing import Dict, List, Optional, Tuple


def poisson_pmf(k: int, lam: float) -> float:
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return (lam ** k) * math.exp(-lam) / math.factorial(k)


def dixon_coles_matrix(lam_h: float, lam_a: float, rho: float = -0.11, max_g: int = 10) -> List[List[float]]:
    mat = [[0.0] * (max_g + 1) for _ in range(max_g + 1)]
    total = 0.0
    for i in range(max_g + 1):
        ph = poisson_pmf(i, lam_h)
        for j in range(max_g + 1):
            p = ph * poisson_pmf(j, lam_a)
            if i == 0 and j == 0:
                p *= max(0.0, 1.0 - lam_h * lam_a * rho)
            elif i == 0 and j == 1:
                p *= max(0.0, 1.0 + lam_h * rho)
            elif i == 1 and j == 0:
                p *= max(0.0, 1.0 + lam_a * rho)
            elif i == 1 and j == 1:
                p *= max(0.0, 1.0 - rho)
            mat[i][j] = p
            total += p
    if total > 0:
        for i in range(max_g + 1):
            for j in range(max_g + 1):
                mat[i][j] /= total
    return mat


def infer_market_total_xg(ou_line: float, odd_over: float, odd_under: float) -> Optional[float]:
    if not (odd_over > 1.01 and odd_under > 1.01 and ou_line > 0):
        return None
    p_o_raw = 1.0 / odd_over
    p_u_raw = 1.0 / odd_under
    target_over = p_o_raw / (p_o_raw + p_u_raw)

    def prob_over_single(lam: float, line: float) -> float:
        k_max = int(math.floor(line))
        p_le = sum(poisson_pmf(k, lam) for k in range(k_max + 1))
        if abs(line - k_max) < 1e-6:
            p_eq = poisson_pmf(k_max, lam)
            p_u = p_le - p_eq
            p_o = 1.0 - p_le
            return p_o / (p_o + p_u) if (p_o + p_u) > 0 else 0.5
        return 1.0 - p_le

    lo, hi = 0.4, 6.5
    frac = round((ou_line - math.floor(ou_line)) * 4) / 4
    base_i = math.floor(ou_line)
    for _ in range(30):
        mid = (lo + hi) / 2.0
        if frac == 0.25:
            p_o = 0.5 * prob_over_single(mid, base_i) + 0.5 * prob_over_single(mid, base_i + 0.5)
        elif frac == 0.75:
            p_o = 0.5 * prob_over_single(mid, base_i + 0.5) + 0.5 * prob_over_single(mid, base_i + 1.0)
        else:
            p_o = prob_over_single(mid, ou_line)
        if p_o < target_over:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2.0, 2)


def _split_lines(line: float) -> List[float]:
    frac = round((line - math.floor(line)) * 4) / 4
    base_i = math.floor(line)
    if abs(frac - 0.25) < 1e-6:
        return [base_i, base_i + 0.5]
    if abs(frac - 0.75) < 1e-6:
        return [base_i + 0.5, base_i + 1.0]
    return [line]


def compute_ah_states(mat: List[List[float]], ah_line: float) -> Tuple[Dict[str, float], Dict[str, float]]:
    lines = _split_lines(ah_line)
    home_st = {"fw": 0.0, "hw": 0.0, "push": 0.0, "hl": 0.0, "fl": 0.0}
    away_st = {"fw": 0.0, "hw": 0.0, "push": 0.0, "hl": 0.0, "fl": 0.0}
    for i, row in enumerate(mat):
        for j, p in enumerate(row):
            diffs = [(i - j) + ln for ln in lines]
            if len(diffs) == 1:
                d = diffs[0]
                if d > 1e-9:
                    home_st["fw"] += p; away_st["fl"] += p
                elif d < -1e-9:
                    home_st["fl"] += p; away_st["fw"] += p
                else:
                    home_st["push"] += p; away_st["push"] += p
            else:
                wins = sum(1 for d in diffs if d > 1e-9)
                pushes = sum(1 for d in diffs if abs(d) <= 1e-9)
                if wins == 2:
                    home_st["fw"] += p; away_st["fl"] += p
                elif wins == 1 and pushes == 1:
                    home_st["hw"] += p; away_st["hl"] += p
                elif wins == 0 and pushes == 1:
                    home_st["hl"] += p; away_st["hw"] += p
                else:
                    home_st["fl"] += p; away_st["fw"] += p
    return home_st, away_st


def compute_ou_states(mat: List[List[float]], ou_line: float) -> Tuple[Dict[str, float], Dict[str, float]]:
    lines = _split_lines(ou_line)
    over_st = {"fw": 0.0, "hw": 0.0, "push": 0.0, "hl": 0.0, "fl": 0.0}
    under_st = {"fw": 0.0, "hw": 0.0, "push": 0.0, "hl": 0.0, "fl": 0.0}
    for i, row in enumerate(mat):
        for j, p in enumerate(row):
            tot = i + j
            diffs = [tot - ln for ln in lines]
            if len(diffs) == 1:
                d = diffs[0]
                if d > 1e-9:
                    over_st["fw"] += p; under_st["fl"] += p
                elif d < -1e-9:
                    over_st["fl"] += p; under_st["fw"] += p
                else:
                    over_st["push"] += p; under_st["push"] += p
            else:
                wins = sum(1 for d in diffs if d > 1e-9)
                pushes = sum(1 for d in diffs if abs(d) <= 1e-9)
                if wins == 2:
                    over_st["fw"] += p; under_st["fl"] += p
                elif wins == 1 and pushes == 1:
                    over_st["hw"] += p; under_st["hl"] += p
                elif wins == 0 and pushes == 1:
                    over_st["hl"] += p; under_st["hw"] += p
                else:
                    over_st["fl"] += p; under_st["fw"] += p
    return over_st, under_st


def eval_five_state(st: Dict[str, float], odds: float, kelly_mult: float = 1.0,
                    kelly_frac: float = 0.25, max_cap: float = 0.05) -> Dict[str, float]:
    b = odds - 1.0
    if b <= 0:
        return {"ev": -1.0, "kelly": 0.0, "fair": 99.0}
    ev = st["fw"] * b + st["hw"] * (b / 2.0) - st["hl"] * 0.5 - st["fl"]
    denom = st["fw"] + 0.5 * st["hw"]
    fair = 1.0 + (st["fl"] + 0.5 * st["hl"]) / denom if denom > 1e-9 else 99.0
    if ev <= 0:
        return {"ev": ev, "kelly": 0.0, "fair": fair}
    # Generalized Kelly via 1D grid/bisection on E[log(1 + f*r)]
    outcomes = [(st["fw"], b), (st["hw"], b / 2.0), (st["push"], 0.0), (st["hl"], -0.5), (st["fl"], -1.0)]
    lo, hi = 0.0, 0.99
    for _ in range(32):
        mid = (lo + hi) / 2.0
        deriv = sum(p * r / (1.0 + mid * r) for p, r in outcomes if p > 0 and (1.0 + mid * r) > 1e-9)
        if deriv > 0:
            lo = mid
        else:
            hi = mid
    f_star = (lo + hi) / 2.0
    stake = min(max_cap, f_star * kelly_frac) * kelly_mult
    return {"ev": ev, "kelly": stake, "fair": fair}


def eval_binary(prob: float, odds: float, kelly_mult: float = 1.0,
                kelly_frac: float = 0.25, max_cap: float = 0.05) -> Dict[str, float]:
    return eval_five_state({"fw": prob, "hw": 0.0, "push": 0.0, "hl": 0.0, "fl": 1.0 - prob},
                           odds, kelly_mult, kelly_frac, max_cap)


def price_match(match: Dict, cal: Dict) -> Dict:
    leagues = cal.get("leagues", {})
    prof = leagues.get(match.get("league"), leagues.get("UEFA", {"rho": -0.11, "congestion": 0.92}))
    lam_h = float(match["homeXg"])
    lam_a = float(match["awayXg"])
    cong = match.get("congestion", "normal")
    if cong == "symmetric":
        lam_h *= prof.get("congestion", 0.92)
        lam_a *= prof.get("congestion", 0.92)
    elif cong == "home_fatigued":
        lam_h *= cal.get("fatigueAttackPenalty", 0.94)
        lam_a *= cal.get("fatigueDefenseBoost", 1.12)
    elif cong == "away_fatigued":
        lam_a *= cal.get("fatigueAttackPenalty", 0.94)
        lam_h *= cal.get("fatigueDefenseBoost", 1.12)

    eff_total = lam_h + lam_a
    ou_line = float(match.get("ouLine", 2.5))
    ou_odds = match.get("ouOdds", [1.90, 1.90])
    inferred = infer_market_total_xg(ou_line, float(ou_odds[0]), float(ou_odds[1]))
    mkt_total = float(match.get("marketTotalXg") or inferred or eff_total)
    match["marketTotalXg"] = round(mkt_total, 2)

    diff = round(abs(eff_total - mkt_total), 2)
    breaker = diff >= float(cal.get("divergenceThreshold", 0.40))
    match["circuitBreaker"] = breaker
    mult = float(cal.get("divergenceStakeMult", 0.50)) if breaker else 1.0
    kf = float(cal.get("kellyFraction", 0.25))
    mc = float(cal.get("maxStakeCap", 0.05))

    mat = dixon_coles_matrix(lam_h, lam_a, float(prof.get("rho", -0.11)))
    p_h = p_d = p_a = p_btts_y = 0.0
    best_sc = (1, 0, 0.0)
    for i, row in enumerate(mat):
        for j, p in enumerate(row):
            if i > j: p_h += p
            elif i == j: p_d += p
            else: p_a += p
            if i > 0 and j > 0: p_btts_y += p
            if i <= 4 and j <= 4 and p > best_sc[2]:
                best_sc = (i, j, p)

    ah_line = float(match.get("ahLine", 0.0))
    ah_h, ah_a = compute_ah_states(mat, ah_line)
    ov_st, un_st = compute_ou_states(mat, ou_line)
    o1x2 = match.get("odds1x2", [2.0, 3.4, 3.6])
    ah_odds = match.get("ahOdds", [1.90, 1.90])

    cands = [
        {"key": "home", "label": f"{match['home']} 胜", "odds": float(o1x2[0]), **eval_binary(p_h, float(o1x2[0]), mult, kf, mc)},
        {"key": "draw", "label": "平局", "odds": float(o1x2[1]), **eval_binary(p_d, float(o1x2[1]), mult, kf, mc)},
        {"key": "away", "label": f"{match['away']} 胜", "odds": float(o1x2[2]), **eval_binary(p_a, float(o1x2[2]), mult, kf, mc)},
        {"key": "ah_home", "label": f"{match['home']} {'+' if ah_line > 0 else ''}{ah_line:g}", "odds": float(ah_odds[0]), **eval_five_state(ah_h, float(ah_odds[0]), mult, kf, mc)},
        {"key": "ah_away", "label": f"{match['away']} {'+' if -ah_line > 0 else ''}{-ah_line:g}", "odds": float(ah_odds[1]), **eval_five_state(ah_a, float(ah_odds[1]), mult, kf, mc)},
        {"key": "over", "label": f"大 {ou_line:g} 球", "odds": float(ou_odds[0]), **eval_five_state(ov_st, float(ou_odds[0]), mult, kf, mc)},
        {"key": "under", "label": f"小 {ou_line:g} 球", "odds": float(ou_odds[1]), **eval_five_state(un_st, float(ou_odds[1]), mult, kf, mc)},
    ]
    btts = match.get("bttsOdds")
    if btts and len(btts) == 2 and float(btts[0]) > 1.01 and float(btts[1]) > 1.01:
        cands.append({"key": "btts_yes", "label": "双方进球：是", "odds": float(btts[0]), **eval_binary(p_btts_y, float(btts[0]), mult, kf, mc)})
        cands.append({"key": "btts_no", "label": "双方进球：否", "odds": float(btts[1]), **eval_binary(1.0 - p_btts_y, float(btts[1]), mult, kf, mc)})

    pos = sorted([c for c in cands if c["ev"] > 0.015], key=lambda x: x["ev"], reverse=True)
    std_pos = [c for c in pos if c["odds"] <= 2.40]
    best_main = std_pos[0] if std_pos else None
    hi_pos = [c for c in pos if c["odds"] >= 2.05 and (not best_main or c["key"] != best_main["key"])]
    best_hi = hi_pos[0] if hi_pos else None

    tag = " (减半仓)" if breaker else ""
    if best_main:
        match["mainPick"] = {
            "label": f"{best_main['label']} @ {best_main['odds']:.2f}{tag}",
            "odds": round(best_main["odds"], 2),
            "market": best_main["key"],
            "ev": f"+{best_main['ev']*100:.2f}%",
            "kelly": f"{best_main['kelly']*100:.2f}%",
            "fair": f"{best_main['fair']:.2f}" if best_main["fair"] < 50 else "-"
        }
        match["bestEv"] = best_main["ev"]
    else:
        match["mainPick"] = {"label": "暂无稳健正 EV (≤2.40) · 建议观望", "odds": 1.0, "market": "pass", "ev": "0.00%", "kelly": "0.00%", "fair": "-"}
        match["bestEv"] = (best_hi["ev"] * 0.5) if best_hi else -1.0

    if best_hi:
        match["highOddsPick"] = {
            "label": f"{best_hi['label']} @ {best_hi['odds']:.2f}{tag}",
            "odds": round(best_hi["odds"], 2),
            "market": best_hi["key"],
            "ev": f"+{best_hi['ev']*100:.2f}%",
            "kelly": f"{best_hi['kelly']*100:.2f}%",
            "fair": f"{best_hi['fair']:.2f}" if best_hi["fair"] < 50 else "-"
        }
    else:
        match["highOddsPick"] = {"label": "无高赔正 EV · 建议放弃", "odds": 0, "market": "pass", "ev": "0.00%", "kelly": "0.00%", "fair": "-"}

    sc_fair = 1.0 / best_sc[2] if best_sc[2] > 0 else 99.0
    # 胜平负方向背离 & 异常高 EV 防过拟合检测（防止仅看总球差值漏掉明显错判）
    inv_1x2 = [1.0 / max(1.01, float(o1x2[0])), 1.0 / max(1.01, float(o1x2[1])), 1.0 / max(1.01, float(o1x2[2]))]
    sum_inv = sum(inv_1x2)
    p_mkt_h, p_mkt_d, p_mkt_a = [v / sum_inv for v in inv_1x2]
    side_div = max(abs(p_h - p_mkt_h), abs(p_a - p_mkt_a))
    match["modelWinProbs"] = [round(p_h, 4), round(p_d, 4), round(p_a, 4)]
    match["marketWinProbs"] = [round(p_mkt_h, 4), round(p_mkt_d, 4), round(p_mkt_a, 4)]
    match["sideDivergence"] = round(side_div, 4)

    overfit_reasons = []
    if side_div >= 0.12:
        overfit_reasons.append(
            f"模型胜负判断与市场明显背离（主胜 模型 {p_h*100:.1f}% vs 市场 {p_mkt_h*100:.1f}%，客胜 模型 {p_a*100:.1f}% vs 市场 {p_mkt_a*100:.1f}%）"
        )
    if best_main and best_main["ev"] >= 0.20:
        overfit_reasons.append(f"稳健主推 EV 高达 +{best_main['ev']*100:.1f}%（≥20% 极罕见，疑似失球均值/主场系数过拟合）")
    if best_hi and best_hi["ev"] >= 0.35:
        overfit_reasons.append(f"高赔方向 EV 高达 +{best_hi['ev']*100:.1f}%（≥35%，切勿盲信数字追冷）")

    overfit = len(overfit_reasons) > 0
    match["overfitAlert"] = overfit
    match["overfitReasons"] = overfit_reasons

    # 触发防过拟合时，强制提醒压低建议仓位（不虚报高把握）
    if overfit and best_main:
        capped_k = min(best_main["kelly"], 0.01)
        match["mainPick"]["kelly"] = f"{capped_k*100:.2f}%*"
        if "(减半仓)" not in match["mainPick"]["label"]:
            match["mainPick"]["label"] += " (复核轻仓)"

    match["scorePick"] = {
        "label": f"{best_sc[0]}-{best_sc[1]} (公允 @{sc_fair:.2f})",
        "odds": round(sc_fair, 2),
        "ev": "高于公允可博",
        "prob": f"{best_sc[2]*100:.2f}%"
    }
    if not best_main:
        match["confidence"] = "疑似过拟合" if (overfit and best_hi) else ("仅高赔博冷" if best_hi else "建议观望")
    elif overfit:
        match["confidence"] = "疑似过拟合"
    elif breaker:
        match["confidence"] = "熔断减半"
    else:
        match["confidence"] = "高把握" if best_main["ev"] >= 0.10 else "正EV可博"
    return match
