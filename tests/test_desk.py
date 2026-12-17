"""No network or model needed."""
import asyncio

import pytest

from agenticq.edge.desk import Desk


def test_private_saved_boards(tmp_path):
    d = Desk(None, tmp_path)
    board = [{"query": "select from x", "spec": {"kind": "line"}}]
    name = "../my monitor"
    d.handle("A", dict(action="save", board=board, name=name))
    assert d.handle("A", dict(action="load", name=name))["board"] == board
    assert d.handle("B", dict(action="list")) == {"names": []}
    with pytest.raises(OSError):
        d.handle("B", dict(action="load", name=name))
    d.handle("A", dict(action="delete", name=name))
    assert not list(tmp_path.rglob("*.json"))


VIEW = {"query": "select sum size by sym from trade", "spec": {"kind": "bar", "title": "Volume"}, "question": "volume by sym?",
        "rows": 8, "watch": {"every": 10}, "monitor": "1b4e28ba-2fa1-11d2-883f-0016d3cca427"}


def test_a_shared_board_carries_definitions_only_to_its_recipient(tmp_path):
    d = Desk(None, tmp_path)
    sent = d.handle("a", dict(action="share", to="b", name="Spike", note="look at 10:25", board=[VIEW], linked=True))
    assert sent == {"shared": "Spike", "to": "b", "views": 1}
    assert d.handle("c", dict(action="shared")) == {"boards": []}
    assert d.handle("a", dict(action="shared")) == {"boards": []}
    [item] = d.handle("b", dict(action="shared"))["boards"]
    assert item["from"] == "a" and item["name"] == "Spike" and item["note"] == "look at 10:25"
    assert item["views"] == 1 and item["opened"] is False and "board" not in item
    # nobody else can open it by its id
    with pytest.raises(OSError):
        d.handle("c", dict(action="open_shared", id=item["id"]))
    got = d.handle("b", dict(action="open_shared", id=item["id"]))
    assert got["from"] == "a" and got["linked"] is True
    # the queries, charts, questions and the rows the sender saw - not the sender's monitor or watch
    assert got["board"] == [{"query": VIEW["query"], "spec": VIEW["spec"], "question": VIEW["question"], "rows": 8}]
    assert d.handle("b", dict(action="shared"))["boards"][0]["opened"] is True
    d.handle("b", dict(action="dismiss_shared", id=item["id"]))
    assert d.handle("b", dict(action="shared")) == {"boards": []}


def test_a_saved_board_can_be_sent_by_name(tmp_path):
    d = Desk(None, tmp_path)
    d.handle("a", dict(action="save", name="Morning", board=[VIEW]))
    assert d.handle("a", dict(action="share", to="b", name="Morning"))["views"] == 1
    [item] = d.handle("b", dict(action="shared"))["boards"]
    assert item["name"] == "Morning"
    with pytest.raises(OSError):
        d.handle("a", dict(action="share", to="b", name="no such board"))


def test_sharing_is_bounded(tmp_path):
    d = Desk(None, tmp_path)
    for bad in (dict(to="a"), dict(to=""), dict(to="b", board=[]), dict(to="b", board=[VIEW] * 9),
                dict(to="b", board=[{"spec": {}}]), dict(to="b", board=["x"])):
        with pytest.raises((ValueError, KeyError, TypeError)):
            d.handle("a", dict(action="share", name="x", **bad))
    for bad in ("../x", "", "0" * 15):
        with pytest.raises(ValueError):
            d.handle("b", dict(action="open_shared", id=bad))
    for i in range(52):
        d.handle("a", dict(action="share", to="b", name=f"n{i}", note="x" * 5000, board=[VIEW]))
    boards = d.handle("b", dict(action="shared"))["boards"]
    assert len(boards) == 50 and len(boards[0]["note"]) == 1000


def test_share_refuses_a_login_that_is_not_there(tmp_path):
    from starlette.applications import Starlette
    from starlette.routing import Route
    from starlette.testclient import TestClient

    async def known(login):
        return login == "b"
    d = Desk(None, tmp_path, known=known)

    class User:
        def __init__(self, app):
            self.app = app

        async def __call__(self, scope, receive, send):
            scope["agq.user"] = "a"
            await self.app(scope, receive, send)
    client = TestClient(User(Starlette(routes=[Route("/api/desk", d.endpoint, methods=["POST"])])))
    r = client.post("/api/desk", json=dict(action="share", to="nobody", name="x", board=[VIEW]))
    assert r.status_code == 400 and "nobody" in r.json()["error"]
    r = client.post("/api/desk", json=dict(action="share", to="b", name="x", board=[VIEW]))
    assert r.json()["to"] == "b"


def test_jobs_use_owner_and_cancel():
    async def demo():
        async def run(user, question):
            return {"answer": user + " " + question}
        d = Desk(run)
        for op in ("background", "schedule"):
            d.handle("A", dict(action=op, question="test", name=op, every_minutes=5))
        await d.jobs[("A", "background")]["task"]
        assert d.handle("B", dict(action="inbox"))["jobs"] == []
        assert d.handle("A", dict(action="inbox"))["jobs"][0]["answer"] == "A test"
        with pytest.raises(ValueError):
            d.handle("A", dict(action="schedule", name="fast", question="x", every_minutes=1))
        d.handle("A", dict(action="cancel_schedule", name="schedule"))
        await d.close()
    asyncio.run(demo())



def test_finished_jobs_hold_no_slot():
    """analyst mode starts a job on every alert: once they finish, they must not use up the user's slots"""
    async def demo():
        async def run(user, question):
            return {"answer": question}
        d = Desk(run)
        for i in range(20):
            d.handle("A", dict(action="background", question=f"q{i}", name=f"alert {i}"))
            await d.jobs[("A", f"alert {i}")]["task"]
        jobs = d.handle("A", dict(action="inbox"))["jobs"]
        assert len(jobs) == 20 and not any(j["running"] for j in jobs) and jobs[0]["question"] == "q0"
        # a finished name may run again
        d.handle("A", dict(action="background", question="again", name="alert 0"))
        await d.jobs[("A", "alert 0")]["task"]
        assert d.handle("A", dict(action="inbox"))["jobs"][-1]["answer"] == "again"
        await d.close()
    asyncio.run(demo())


def test_running_jobs_are_capped():
    async def demo():
        gate = asyncio.Event()

        async def run(user, question):
            await gate.wait()
            return {"answer": question}
        d = Desk(run)
        for i in range(8):
            d.handle("A", dict(action="background", question="q", name=f"j{i}"))
        with pytest.raises(ValueError):
            d.handle("A", dict(action="background", question="q", name="one too many"))
        with pytest.raises(ValueError):
            d.handle("A", dict(action="background", question="q", name="j0"))     # still running
        d.handle("B", dict(action="background", question="q", name="j0"))         # another user's own slots
        gate.set()
        await d.close()
    asyncio.run(demo())


@pytest.mark.parametrize("by_name", [False, True])
def test_board_layout_and_text_survive_handoff(tmp_path, by_name):
    d = Desk(None, tmp_path)
    layout = dict(columns=2, sizes=["standard"] * 4, grouped=False, lead=-1)
    note = {"kind": "text", "title": "Context", "text": "First line\n<second>"}
    board = [VIEW, VIEW, VIEW, {"spec": note, "query": "ignored", "watch": {}, "rows": 5}]
    args = dict(board=board, layout=layout)
    if by_name:
        d.handle("a", dict(action="save", name="Recap", **args))
        saved = d.handle("a", dict(action="load", name="Recap"))
        assert saved["layout"] == layout and saved["board"][-1] == {"spec": note}
        args = {}
    d.handle("a", dict(action="share", name="Recap", to="b", **args))
    [item] = d.handle("b", dict(action="shared"))["boards"]
    opened = d.handle("b", dict(action="open_shared", id=item["id"]))
    assert opened["layout"] == layout and opened["board"][-1] == {"spec": note}
    assert "watch" not in opened["board"][0]


@pytest.mark.parametrize("layout", [None, {"columns": 2}, {"columns": 5, "sizes": ["large"]},
                                     {"columns": 2, "sizes": ["huge"]}, {"columns": 2, "sizes": []}])
def test_invalid_layout_not_persisted(tmp_path, layout):
    d = Desk(None, tmp_path)
    for action in ("save", "share"):
        with pytest.raises(ValueError):
            d.handle("a", dict(action=action, to="b", board=[VIEW], name="bad", layout=layout))
    assert d.handle("a", dict(action="list")) == {"names": []}
    assert d.handle("b", dict(action="shared")) == {"boards": []}
