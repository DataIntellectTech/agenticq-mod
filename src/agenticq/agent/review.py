"""After the agent answers: a reviewer, then a presenter - each one model call with its own prompt
(prompts/), filled from the turn's live context.

  review   a sceptical second analyst: holds the queries that actually ran (qsp's rewrite) to the
           question, and the answer to the results and the number check. Its verdict - pass,
           revise (the agent is sent back once, with exact instructions), flag (caveats the reader
           must see) - is the agent loop's to act on
  present  the answer and the receipted results as a document (report v3, report_doc): checked against the
           results - receipts, columns, chart kinds - and against the answer's own figures, repaired
           once, or replaced by a plain page
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from . import report_doc as RD
from . import stats as S
from . import templates as T
from .llm import LLM, AgentError

log = logging.getLogger("agenticq.agent")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
ROLES = ("critic", "presenter")


def numbers_in(*texts: str) -> set[str]:
    return {m.group(0).replace(",", "") for t in texts for m in NUMBER.finditer(t or "")}


def result_view(rid: str, r: dict, small: int = 40, head: int = 15) -> dict:
    """a result as a role sees it: its query as qsp ran it, columns and types, rows, statistics"""
    st = S.of(r)
    types = r.get("types") if isinstance(r.get("types"), str) else ""
    return {"receiptId": rid, "query": str(r.get("rewritten") or r.get("query") or "")[:3000], "rows": st["rows"],
            "truncated": st["truncated"],
            "columns": [{"name": c, "type": types[i] if i < len(types) else "", "stats": st["columns"].get(c)}
                        for i, c in enumerate(r.get("columns") or [])],
            "data": S.sample(r, small, head)}


def ctx(user: str, question: str, guidance: str) -> dict:
    return {"user": user, "question": question, "guidance": guidance.strip() or "none"}


async def review(llm: LLM, model: str, user: str, question: str, guidance: str, answer: str,
                 results: dict[str, dict], refused: list[dict], check: Any, final: bool) -> dict:
    """the reviewer's verdict: {verdict: pass|revise|flag, issues: [{severity, problem, instruction}]}"""
    allowed = {"pass", "flag"} if final else {"pass", "flag", "revise"}
    rules = ("This is the final review: the answer can't be sent back now. Verdict pass or flag; flag lists what "
             "the reader must know.") if final else (
             "You may send the answer back once: verdict revise, each issue with an exact instruction - which query "
             "to change and how, or what to state differently.")
    c = {**ctx(user, question, guidance),
         "results": json.dumps([result_view(rid, r, small=20, head=10) for rid, r in results.items()], default=str, indent=1),
         "refused": json.dumps(refused[-6:], default=str, indent=1) if refused else "none",
         "answer": answer, "check": json.dumps(check, default=str), "round_rules": rules}

    def errs(x: Any) -> list[str]:
        if not isinstance(x, dict) or x.get("verdict") not in allowed:
            return [f"verdict must be one of {', '.join(sorted(allowed))}"]
        if not isinstance(x.get("issues", []), list):
            return ["issues must be a list"]
        return []
    r = await llm.json(model, T.prompt("critic", c), [{"role": "user", "content": "Review it."}], role="critic", check=errs)
    r["issues"] = [i for i in r.get("issues") or [] if isinstance(i, dict)]
    return r


async def present(llm: LLM, model: str, user: str, question: str, guidance: str, answer: str,
                  results: dict[str, dict], issues: list[dict], reasoning: str | None = None) -> tuple[dict, bool]:
    """the page (report v3, report_doc), and whether it is the plain one (the presenter's could not be used).

    The presenter designs a document: the analyst's answer placed block by block - word for word, so
    its figures are the ones the check traced - with figures set beside the paragraphs about them, a
    few words of its own and notes. Its page is checked: every figure names a real result and columns
    of the right kind, and every figure in its own words is one the answer states. A page that fails is
    sent back once with what is wrong, then what is still wrong is left out (a figure, an item); only a
    page with nothing sound left is replaced by the plain one. Any answer block it leaves out whose
    figures it doesn't show another way is put back where it belongs - no second call"""
    blocks = RD.answer_blocks(answer)
    res = [result_view(rid, r) for rid, r in results.items() if r.get("result")]
    payload = {"question": question, "answer_blocks": blocks, "review": issues, "results": res}
    allowed = numbers_in(question, answer, " ".join(f"{i.get('problem', '')}" for i in issues))

    def finish(doc: dict) -> dict:
        """the page, with the answer blocks it left out put back in place, as the browser draws it"""
        full = RD.complete(doc, blocks, question, results)
        if full is not doc:
            log.info(json.dumps({"event": "presenter", "outcome": "completed", "model": model,
                                 "restored": [n for n in RD.placed(full) if n not in RD.placed(doc)][:12]}))
        return RD.normalise(full, blocks, results)
    try:
        doc = await llm.json(model, T.prompt("presenter", {**ctx(user, question, guidance), "charts": RD.charts_prompt()}),
                             [{"role": "user", "content": json.dumps(payload, default=str)}], role="presenter",
                             check=lambda x: RD.validate(RD.coerce(x), results, blocks, allowed), reasoning=reasoning)
        return finish(RD.coerce(doc)), False
    except AgentError as e:
        log.warning(json.dumps({"event": "presenter", "outcome": "rejected", "model": model, "why": str(e)[:600]}))
        # the presenter's last page, without what is wrong with it
        kept = RD.salvage(RD.coerce(llm.last), results, blocks, allowed)
        if kept and not RD.validate(kept, results, blocks, allowed):
            return finish(kept), False
        return RD.fallback(question, blocks, results, issues), True
