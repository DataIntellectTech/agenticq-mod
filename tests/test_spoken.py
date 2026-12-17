"""A spoken answer: what a voice client asks of the agent. No q or qsp needed."""

from agenticq.agent import prompt as P


def test_spoken_style_is_added_to_the_prompt():
    plain = P.system_prompt("ctrl_eng", None, "", "")
    spoken = P.system_prompt("ctrl_eng", None, "", "", style="spoken")
    assert "will be spoken" not in plain
    assert "will be spoken" in spoken and spoken.startswith(plain)


def test_an_unknown_style_changes_nothing():
    assert P.system_prompt("u", None, "", "", style="shouted") == P.system_prompt("u", None, "", "")


def test_a_spoken_question_may_be_misheard():
    p = P.system_prompt("u", None, "", "", style="spoken,heard")
    assert "will be spoken" in p and "This question was spoken" in p and p.index("will be spoken") < p.index("was spoken")
    assert P.style_list("heard, nonsense,heard") == ["heard"]


def test_a_briefing_asks_for_several_angles_ready_to_chart():
    p = P.system_prompt("u", None, "", "", style="spoken,heard,briefing")
    assert "This is a briefing" in p and p.index("will be spoken") < p.index("This is a briefing")
    assert "one query for each" in p and "thirty rows" in p
    assert P.style_list("spoken,briefing") == ["spoken", "briefing"]
