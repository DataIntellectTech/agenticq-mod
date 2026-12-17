"""Offline policy rehearsal and definition review. Run as the data steward on staging copies."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from .edge.analysis import Invalid, evaluate, recipe
from .paths import home, qsp_home


def offline(**env):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        work = env.pop("work", [])
        (root / "in").write_text(json.dumps([dict(owner=w["owner"], query=w["query"], need=bool(w.get("recipe"))) for w in work]))
        paths = [str(home()), str(qsp_home() or home()), os.getenv("QPATH", "")]
        settings = {**os.environ, "QPATH": os.pathsep.join(paths), "AQ_IMPACT_STORE": "",
                    "AQ_IMPACT_IN": str(root / "in"), "AQ_IMPACT_OUT": str(root / "out")}
        settings.update({"AQ_IMPACT_" + k.upper(): str(v) for k, v in env.items()})
        proc = subprocess.run(["q", str(home() / "di/agenticq/bin/impact.q"), "-q"], env=settings, cwd=root,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
        if proc.returncode or not (root / "out").is_file():
            raise RuntimeError("Policy rehearsal failed. " + proc.stderr[-1200:])
        output = json.loads((root / "out").read_text())
        if work:
            for task, record in zip(work, output, strict=True):
                rows = record.pop("observations", None)
                if task.get("recipe") and env.get("measure") and record["allowed"]:
                    try:
                        result = evaluate(rows, recipe(task["recipe"]))
                        record["conclusion"] = result["observed"]["state"]
                    except (Invalid, OverflowError, TypeError):
                        record["conclusion"] = "unavailable"
        return output


def inventory(desk, policies, store=None):
    users = {}
    for policy in policies:
        with (policy / "members.csv").open() as f:
            for member in csv.DictReader(f):
                login = member["user"]
                if login:
                    users[hashlib.sha256(login.encode()).hexdigest()] = login
    if store:
        yield from offline(store=store.resolve())
    for folder in sorted(desk.iterdir()):
        if not folder.is_dir() or not re.fullmatch("[a-f0-9]{64}", folder.name):
            continue
        for path in sorted(folder.rglob("*.json")):
            data = json.loads(path.read_text())
            owner = data.get("owner") or users.get(folder.name)
            if not owner or hashlib.sha256(owner.encode()).hexdigest() != folder.name:
                raise ValueError(f"Cannot identify owner of {path}. Check the membership snapshot.")
            if "board" in data:
                kind = "handoff" if path.parent.name == "shared" else "board"
                for i, item in enumerate(data["board"], 1):
                    if item.get("query"):
                        yield dict(owner=owner, name=data["name"], slot=i, kind=kind, query=item["query"],
                                   recipe=item.get("finding"))
            elif path.parent.name == "findings":
                yield dict(owner=owner, name=data["title"], kind="finding", measure=data["measure"],
                           recipe=data["recipe"], query=data["query"], state=data["state"],
                           watched=bool(data["watch"]))
            elif path.parent.name == "schedules" and data.get("expires", 0) > time.time():
                for query in data["queries"]:
                    yield dict(owner=owner, name=data["name"], kind="schedule", query=query)


def normalized(label):
    return re.sub(r"\s+", " ", re.sub(r"\d+(?:[.:-]\d+)*", "#", label.casefold())).strip()


def compare(work, before, after, definitions_changed):
    groups = defaultdict(dict)
    impacts = []
    for w, old, new in zip(work, before, after, strict=True):
        if old["allowed"] != new["allowed"]:
            status = "blocked" if old["allowed"] else "newly allowed"
        elif not new["allowed"]:
            status = "already refused"
        elif "error" in (old["digest"], new["digest"]):
            status = "execution failed"
        elif old["digest"] != new["digest"]:
            status = "result changed"
        elif old["rewrite"] != new["rewrite"]:
            status = "rewrite changed"
        elif definitions_changed:
            status = "review policy dependencies"
        else:
            status = "no difference detected"
        impact = {k: w[k] for k in ("owner", "name", "kind", "slot", "watched") if k in w}
        impact["status"] = status
        if "conclusion" in old or "conclusion" in new:
            impact["before"] = old.get("conclusion", "refused")
            impact["after"] = new.get("conclusion", "refused")
            if {impact["before"], impact["after"]} <= {"above", "below", "equal"}:
                impact["direction_changed"] = impact["before"] != impact["after"]
        impacts.append(impact)
        if w["kind"] not in ("finding", "answer") or not old["allowed"] or not old["template"]:
            continue
        label = normalized(w.get("measure", w["name"]))
        cfg = w.get("recipe", {})
        key = (old["template"], *(cfg.get(k) for k in ("metric", "method", "weight", "stratum")))
        group = groups[(w["kind"], label)]
        alt = group.setdefault(key, dict(uses=0, examples=[], **{k: old[k] for k in ("template", "params", "example", "tables")}))
        alt["uses"] += 1
        alt["examples"].append({k: w[k] for k in ("owner", "name", "query", "recipe", "state") if k in w})
    conflicts = [{"measure": label, "source": kind, "variants": list(g.values())}
                 for (kind, label), g in groups.items() if len(g) > 1]
    return dict(counts=dict(Counter(x["status"] for x in impacts)), workloads=impacts, disagreements=conflicts)


def proposals(report, dest):
    # A review bundle only. Running this command never writes into a policy.
    with (dest/"terms.proposed.csv").open("x", newline="") as tf, (dest/"tests.proposed.csv").open("x", newline="") as cf:
        terms, tests = csv.writer(tf), csv.writer(cf)
        terms.writerow(["term", "meaning", "formula", "q", "tables", "caveat", "params", "example"])
        tests.writerow(["user", "query", "expect", "value", "note"])
        for i, issue in enumerate(report["disagreements"], 1):
            for j, v in enumerate(issue["variants"], 1):
                w = v["examples"][0]
                name = f"candidate{i}v{j}"
                cfg = w.get("recipe", {})
                formula = " ".join(str(cfg.get(k, "")) for k in ("method", "metric", "weight")).strip()
                terms.writerow([name, issue["measure"], formula or "Review aggregation and weighting", v["template"],
                                v["tables"], "Review scope and aggregation before adopting", v["params"], v["example"]])
                tests.writerow([w["owner"], w["query"], "runs", "", name + " source admission"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("before", "after", "desk", "out", "store", "db"):
        ap.add_argument("--"+key, type=Path, required=key not in ("store", "db"))
    ap.add_argument("--measure", action="store_true", help="Also execute via both QSP policies on an isolated staging database")
    args = ap.parse_args(argv)
    if args.measure and not args.db:
        ap.error("--measure requires --db")
    policies = [args.before.resolve(), args.after.resolve()]
    work = list(inventory(args.desk, policies, args.store))
    runs = [offline(work=work, policy=p, db=args.db.resolve() if args.db else "", measure=int(args.measure))
            for p in policies]

    def deps(p):
        return {f.name: f.read_bytes() for f in p.iterdir() if f.name in ("defs.q", "terms.csv", "config.csv", "functions.csv")}
    report = compare(work, *runs, deps(policies[0]) != deps(policies[1]))
    args.out.mkdir(parents=True, mode=0o700, exist_ok=False)
    (args.out/"impact.json").write_text(json.dumps({**report, "measured": args.measure}, indent=2))
    proposals(report, args.out)
    print(json.dumps({"counts": report["counts"], "definition_reviews": len(report["disagreements"])}))


if __name__ == "__main__":
    main()

