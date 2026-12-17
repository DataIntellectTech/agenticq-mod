"""Deterministic stress tests over one bounded, current QSP result. No query evaluation here."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from math import fsum, isclose, isfinite
from statistics import mean
import re


class Invalid(ValueError):
    pass


def number(x):
    return type(x) in (float, int) and abs(x) < 1e150 and isfinite(x)


def recipe(raw):
    """Only instructions for calculating a comparison may travel with a chart."""
    if not isinstance(raw, dict):
        raise Invalid("Choose a measure.")
    out = {}
    for key in ("metric", "group", "left", "right", "weight", "stratum", "time", "known", "second", "event"):
        value = raw.get(key)
        if value in (None, ""):
            continue
        if not isinstance(value, str) or len(value) > 160 or not value.strip():
            raise Invalid("Invalid field or label.")
        out[key] = value
    for key, default, choices in (("method", "mean", ("mean", "sum", "weighted", "latest")),
                                  ("direction", "above", ("above", "below"))):
        out[key] = raw.get(key, default)
        if out[key] not in choices:
            raise Invalid("Choose a valid " + key)
    for key, default, lo, hi in (("threshold", 0, -1e100, 1e100), ("second_threshold", 0, -1e100, 1e100),
                                 ("streak", 1, 1, 1000), ("gap", 0, 0, 31536000), ("horizon", 24, 0.001, 8760)):
        x = raw.get(key, default)
        if not number(x) or not lo <= x <= hi or (key == "streak" and int(x) != x):
            raise Invalid("Invalid " + key)
        out[key] = x
    if not out.get("metric"):
        raise Invalid("Choose a numeric measure.")
    if out["method"] == "weighted" and "weight" not in out:
        raise Invalid("Weighted means need a positive weight column.")
    if ("left" in out or "right" in out) and "group" not in out:
        raise Invalid("Choose a group column for the labels.")
    if (out["method"] == "latest" or "known" in out or "event" in out) and "time" not in out:
        raise Invalid("Choose an event time for replay.")
    return out


def stamp(value):
    """Normalize q date, timestamp and intraday time. Preserve sub-microsecond ordering."""
    if not isinstance(value, str):
        raise Invalid("Time columns must contain dates, timestamps or times of day.")
    s = value.strip().replace("D", "T").replace("Z", "+00:00")
    if re.match(r"^\d\d:", s):
        s = "1970-01-01T" + s
    s = re.sub(r"^(\d{4})\.(\d\d)\.(\d\d)", r"\1-\2-\3", s)
    try:
        x = datetime.fromisoformat(s)
        delta = x.astimezone(timezone.utc).replace(tzinfo=None) if x.tzinfo else x
        delta -= datetime(1970, 1, 1)
    except (ValueError, OverflowError):
        raise Invalid("Use ISO or q dates and times in one time zone.") from None
    fraction = re.search(r":\d\d\.(\d+)", s)
    nano = int((fraction[1] + "000000000")[:9]) if fraction else 0
    return ((delta.days * 86400 + delta.seconds) * 10**9) + nano


def aggregate(rows, method):
    if not rows:
        return None
    if method != "latest":
        rows = [r for r in rows if r["y"] is not None]
        if not rows:
            return None
    if method == "sum":
        return fsum(r["y"] for r in rows)
    if method == "weighted":
        return fsum(r["y"] * r["w"] for r in rows) / fsum(r["w"] for r in rows)
    if method == "latest":
        t = max(r["t"] for r in rows)
        last = [r for r in rows if r["t"] == t]
        if len(last) != 1:
            return None
        return last[0]["y"]
    return mean(r["y"] for r in rows)


def comparison(a, b):
    if a is None or b is None:
        return {"state": "insufficient", "a": a, "b": b}
    state = "equal" if isclose(a, b, rel_tol=1e-12) else "above" if a > b else "below"
    return {"state": state, "a": a, "b": b, "delta": a-b}


def backtest(points, cfg):
    """Walk observations in availability order, independently for each entity."""
    grouped = defaultdict(list)
    for r in points:
        grouped[r["g"]].append(r)
    alerts, hits, misses = [], 0, 0
    leads = []
    for key, rows in grouped.items():
        count, last, triggers = 0, None, []
        for r in sorted(rows, key=lambda p: p["at"]):
            if last is not None and cfg["gap"] and r["at"]-last > cfg["gap"]*1e9:
                count = 0
            last = r["at"]
            condition = r["y"] is not None and (r["y"] > cfg["threshold"] if cfg["direction"] == "above"
                                                  else r["y"] < cfg["threshold"])
            if "second" in cfg:
                condition = condition and number(r["z"]) and r["z"] > cfg["second_threshold"]
            count = count+1 if condition else 0
            if count == cfg["streak"]:
                triggers.append(r)
                alerts.append((r["at"], key, r["label"]))
        if "event" in cfg:
            # Each alert can anticipate at most one later event, and vice versa.
            i = 0
            for event in sorted((p for p in rows if p["event"]), key=lambda p: p["t"]):
                while i < len(triggers) and event["t"]-triggers[i]["at"] > cfg["horizon"]*36e11:
                    i += 1
                if i < len(triggers) and triggers[i]["at"] < event["t"]:
                    leads.append((event["t"]-triggers[i]["at"])/60e9)
                    hits += 1
                    i += 1
                else:
                    misses += 1
    alerts.sort()
    result = {"count": len(alerts), "alerts": [{"group": g, "at": t} for _, g, t in alerts[:30]]}
    if "event" in cfg:
        result.update(hits=hits, misses=misses, unmatched=len(alerts)-hits,
                      meanLeadMinutes=mean(leads) if leads else None)
    return result


def evaluate(rows, cfg, scenario=None, cutoff=None):
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise Invalid("Need a nonempty table. Check the current scope.")
    columns = list(rows[0])
    fields = ("metric", "group", "stratum", "time", "known", "weight", "second", "event")
    if any(cfg[k] not in columns for k in fields if k in cfg):
        raise Invalid("A required column is unavailable. Recheck the definition.")
    if cutoff and "time" not in cfg:
        raise Invalid("Choose a time column before replay.")
    bound = stamp(cutoff) if cutoff else None
    points, timeline = [], {}
    for row in rows:
        t = stamp(row.get(cfg["time"])) if "time" in cfg else 0
        at = max(t, stamp(row.get(cfg["known"]))) if "known" in cfg else t
        label = row.get(cfg["known"] if "known" in cfg and at > t else cfg.get("time"))
        if "time" in cfg:
            timeline[at] = label
        if bound is not None and at > bound:
            continue
        if any(row.get(cfg[k]) is None for k in ("group", "stratum") if k in cfg):
            raise Invalid("Remove missing group labels in the source query.")
        y, w = row.get(cfg["metric"]), row.get(cfg.get("weight"), 1)
        if "weight" in cfg and (not number(w) or w <= 0):
            raise Invalid("Every weight must be positive.")
        event = row.get(cfg.get("event"), 0)
        if "event" in cfg and event not in (0, 1):
            raise Invalid("Outcome must be a complete 0/1 event flag.")
        points.append(dict(t=t, at=at, label=label, g=str(row.get(cfg.get("group"), "All")),
                           s=str(row.get(cfg.get("stratum"), "")), w=w, y=y if number(y) else None,
                           z=row.get(cfg.get("second")), event=event))
    data = [r for r in points if r["y"] is not None]
    if not data:
        raise Invalid("No numeric observations in scope at this point.")
    groups = sorted({r["g"] for r in data})
    strata = sorted({r["s"] for r in data}) if "stratum" in cfg else []
    if len(groups) > 250 or len(strata) > 100:
        raise Invalid("Aggregate first to at most 250 groups and 100 strata.")
    cfg = dict(cfg)
    if "group" in cfg and not cfg.get("left"):
        cfg["left"] = groups[0]
        if len(groups) > 1 and not cfg.get("right"):
            cfg["right"] = groups[1]
    left, right = cfg.get("left", "All"), cfg.get("right")
    if left == right:
        raise Invalid("Choose different groups.")
    method = cfg["method"]
    # A missing last sample must not quietly fall back to an older reading.
    population = points if method == "latest" else data
    a = [r for r in population if r["g"] == left]
    b = [r for r in population if r["g"] == right]

    def pair(x, y, how=method):
        return comparison(aggregate(x, how), aggregate(y, how) if right else cfg["threshold"])

    observed = pair(a, b)
    tests, breakdown = [], []

    def test(label, result):
        tests.append(dict(name=label, **result, changed="insufficient" not in (result["state"], observed["state"])
                          and result["state"] != observed["state"]))

    for other in ("mean", "weighted", "sum"):
        if other != method and (other != "weighted" or "weight" in cfg) and (right or "sum" not in (method, other)):
            test({"mean": "Equal rows", "weighted": "Weighted mean", "sum": "Totals"}[other], pair(a, b, other))
    if "time" in cfg:
        for label, recent in (("Earlier half", False), ("Later half", True)):
            mid = (min(r["t"] for r in data)+max(r["t"] for r in data))//2
            test(label, pair(*[[r for r in rs if (r["t"] > mid) == recent] for rs in (a, b)]))
    if method != "latest" and len(a) >= 4 and (not right or len(b) >= 4):
        test("Trim each extreme", pair(*[sorted(rs, key=lambda r:r["y"])[1:-1] for rs in (a, b)]))
    for s in strata:
        ab = pair(*[[r for r in rs if r["s"] == s] for rs in (a, b)])
        breakdown.append({"name": s, **ab})
        test("Without " + s, pair(*[[r for r in rs if r["s"] != s] for rs in (a, b)]))
    common = [r for r in breakdown if r["state"] != "insufficient"]
    if common:
        test("Equal shared strata", comparison(mean(r["a"] for r in common), mean(r["b"] for r in common)))
    times = sorted(timeline)
    ticks = [timeline[times[i]] for i in sorted({round(j*(len(times)-1)/119) for j in range(120)})] if times else []
    result = dict(observed=observed, tests=tests, strata=breakdown, recipe=cfg, groups=groups,
                  included=[sum(r["y"] is not None for r in part) for part in (a, b)], omitted=len(points)-len(data), ticks=ticks, cutoff=cutoff)
    if times:
        result["replay"] = backtest(points, cfg)
    if scenario is not None:
        if not isinstance(scenario, dict):
            raise Invalid("Invalid scenario.")
        change, exclude = scenario.get("change", 0), scenario.get("exclude", "")
        if not number(change) or not -100 <= change <= 1000 or (exclude and exclude not in strata):
            raise Invalid("Choose an available stratum or a change between -100 and 1000 percent.")
        variant = pair([dict(r, y=r["y"]*(1+change/100)) for r in a if not exclude or r["s"] != exclude],
                       [r for r in b if not exclude or r["s"] != exclude])
        result["scenario"] = dict(change=change, exclude=exclude, **variant)
    return result
