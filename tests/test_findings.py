"""Finding comparisons, temporal semantics, private evidence and policy rehearsal."""
import asyncio
import csv
import json
import shutil

import pytest

from agenticq.edge.analysis import Invalid, evaluate, recipe, stamp
from agenticq.edge.desk import Desk
from agenticq.edge.findings import Findings
from agenticq.impact import main
from agenticq.paths import qsp_home


def test_reversal_scenario_and_missing_group():
    rows = [dict(site=s, brand=b, rate=y, n=w) for s, b, y, w in
            [("sea", "A", 8, 9), ("sea", "B", 9, 1), ("land", "A", 1, 1), ("land", "B", 2, 9)]]
    cfg = recipe(dict(group="brand", metric="rate", weight="n", stratum="site", method="weighted"))
    result = evaluate(rows, cfg, {"change": -50, "exclude": "sea"})
    assert result["observed"]["a"] == 7.3 and result["observed"]["b"] == 2.7
    assert result["scenario"]["a"] == 0.5 and result["scenario"]["b"] == 2
    assert next(t for t in result["tests"] if t["name"] == "Equal shared strata")["changed"]
    assert evaluate(rows[::2], result["recipe"])["observed"]["state"] == "insufficient"
    with pytest.raises(Invalid):
        evaluate(rows, cfg, {"change": -101})
    with pytest.raises(Invalid):
        evaluate([{**rows[0], "n": 0}], cfg)


def test_late_data_gap_and_backtest():
    rows = [dict(time="10:0"+str(i), known="10:0"+str(k), v=y, count=n, fault=f)
            for i, k, y, n, f in [(0, 0, 6, 1, 0), (1, 3, 20, 1, 0), (2, 2, 9, 1, 0),
                                  (3, 4, 1, 1, 0), (4, 5, 9, 0, 1), (5, 6, None, 1, 1)]]
    cfg = recipe(dict(time="time", known="known", metric="v", method="latest", threshold=5,
                      second="count", streak=2, gap=90, event="fault", horizon=1))
    before = evaluate(rows, cfg, cutoff="10:02")
    assert before["observed"]["a"] == 9 and before["replay"]["count"] == 0
    assert before["replay"]["misses"] == 0
    final = evaluate(rows, cfg)
    assert final["replay"] == dict(alerts=[dict(at="10:03", group="All")], count=1,
                                   hits=1, misses=1, unmatched=0, meanLeadMinutes=1)
    assert final["observed"]["state"] == "insufficient"
    assert stamp("2026.10.01D00:00:00.000000003") - stamp("2026-10-01T00:00:00Z") == 3


def test_private_watch_and_handoff(tmp_path):
    class Backend:
        refused = invalid = False
        values = {"a": 12, "b": 4}

        async def call(self, user, op, args, sid):
            assert op == "receipt" and sid == "session"
            return {"ok": True, "data": {"receipt": {"query": "source", "sig": "signature"}, "verified": not self.invalid}}

        async def json(self, op, user, args):
            assert op == "evidence" and args == {"query": "source"}
            rows = [{"v": self.values[user]}]
            return {"ok": not self.refused, "data": {"full": rows, "head": {"result": rows}, "receipt": {"id": "fresh"}}}

    async def exercise():
        desk = Desk(None, tmp_path)
        q = Backend()
        service = Findings(desk, q, None)
        request = dict(action="save", session="session", receipt="ref", recipe={"metric": "v", "threshold": 10})
        q.invalid = True
        with pytest.raises(Invalid):
            await service.handle("a", request)
        q.invalid = False
        first = await service.handle("a", request)
        fid = first["finding"]["id"]
        assert first["observed"]["state"] == "above"
        with pytest.raises(Invalid):
            await service.handle("b", dict(action="run", id=fid))
        await service.handle("a", dict(action="note", id=fid, body="question", kind="question"))
        await service.handle("a", dict(action="watch", id=fid, minutes=5))
        for paused in (False, True):
            item = service.read("a", fid)
            item["next"] = 0
            service.write(item)
            q.values["a"], q.refused = 7, paused
            await Findings(desk, q, None).check_due(item)
            reread = service.read("a", fid)
            assert reread["changed"] and reread["paused"] is paused
            assert reread["history"][-1]["state"] == "below" and len(reread["notes"]) == 1
            if not paused:
                assert reread["change"]["previous"] == "above"
                ack = await service.handle("a", dict(action="ack", id=fid, changed=reread["changed"]))
                assert "changed" not in ack
        q.refused = False
        desk.handle("a", dict(action="share", to="b", board=[dict(spec=dict(kind="table", caption="12", title="above"),
                    query="source", rows=1, question="12", finding={**first["recipe"], "observed": first["observed"]})]))
        bid = desk.handle("b", dict(action="shared"))["boards"][0]["id"]
        chart = desk.handle("b", dict(action="open_shared", id=bid))["board"][0]
        assert chart == {"query": "source", "spec": {"kind": "table"}, "finding": first["recipe"]}
        other = await service.handle("b", {**request, "action": "run", "chart": True, "recipe": chart["finding"]})
        assert other["rows"] == first["rows"] and other["observed"]["state"] == "below"
        assert other["chart"]["result"] == [{"v": 4}]

    asyncio.run(exercise())

def test_policy_rehearsal(tmp_path):
    root = qsp_home()
    if not root or not shutil.which("q"):
        pytest.skip("requires KDB-X and the QSP example")
    example = root / "di/qsp/examples/windfleet"
    db = example / "windfleetdb"
    if not db.is_dir():
        pytest.skip("build the windfleet HDB to run the policy comparison")
    before, after = example / "policy", tmp_path / "proposal"
    shutil.copytree(before, after)
    members = after / "members.csv"
    members.write_text(members.read_text().replace("ops_lead,ops", "ops_lead,northsea"))
    desk = Desk(None, tmp_path / "desk")
    desk.handle("ops_lead", dict(action="save", name="contracts",
                                 board=[dict(spec={"kind": "table"}, query="select warrantyContract from turbines")]))
    for i, group in enumerate(("site", "manufacturer")):
        folder = desk.home("ops_lead") / "findings"
        folder.mkdir(exist_ok=True)
        desk.write(folder / f"{i}.json", dict(owner="ops_lead", title=group, measure="turbines",
                   query="select n:count turbine by " + group + " from turbines", recipe={"metric": "n", "method": "sum", "threshold": 20},
                   state="above", watch=300))
    out = tmp_path / "review"
    main(["--before", str(before), "--after", str(after), "--db", str(db), "--desk", str(desk.root),
          "--measure", "--out", str(out)])
    report = json.loads((out/"impact.json").read_text())
    assert report["counts"]["blocked"] == 1
    assert report["counts"]["result changed"] == 2
    assert all(w["direction_changed"] for w in report["workloads"] if w["kind"] == "finding")
    assert len(report["disagreements"]) == 1
    with (out/"tests.proposed.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 2

