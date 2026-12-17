"""What a voice line says while agenticq works, and how an answer is said.

agenticq answers in 10 to 60 seconds: it reads the policy, plans, runs queries through qsp, and
checks every figure against the receipts. Silence that long on a phone or a radio sounds like a
dead line. The Narrator turns agenticq's stream of events into a few short spoken lines:

  - an acknowledgement at once, before agenticq has said anything;
  - what it is doing, in plain words ("Looking at customer interruptions for 14 November"), never
    what it has found: an intermediate figure is unchecked, and a listener cannot tell it from the
    answer;
  - no more than one line every few seconds, the most telling one when several arrive together;
  - a heartbeat when nothing has been said for a while, and after a long wait an offer to send the
    answer as a message instead;
  - then the answer, made speakable: its spoken lead, ids said as what they are, no markdown, no
    receipt ids, and whether every figure in it traced to the data.

Pure code - no I/O, and the clock is passed in - so it is tested without a server.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]


@dataclass
class Line:
    kind: str           # ack | progress | heartbeat | answer | check | error | info
    say: str            # what is spoken
    detail: str = ""    # what is shown beside it (the full answer, for kind answer)

    def as_dict(self) -> dict:
        return {"kind": self.kind, "say": self.say, "detail": self.detail}


# ------------------------------------------------------------------ the vocabulary


@dataclass
class Vocab:
    """How one domain's words are said. Loaded from a JSON file (vocab/*.json):
      tables   table -> how it is said in a progress line
      terms    term -> how it is said
      codes    code -> name, for the |code filter in ids
      ids      [{"pattern": regex, "say": template}] - {1} is group 1; {1|int} drops leading zeros,
               {1|code} looks the group up in codes, {1|spell} says it letter by letter,
               {1|date8} says a yyyymmdd date
      words    whole word -> how it is said (units, abbreviations)
      hints    phrases a speech recogniser should expect (names of places, terms)"""
    tables: dict[str, str] = field(default_factory=dict)
    terms: dict[str, str] = field(default_factory=dict)
    codes: dict[str, str] = field(default_factory=dict)
    ids: list[tuple[re.Pattern, str]] = field(default_factory=list)
    words: dict[str, str] = field(default_factory=dict)
    hints: list[str] = field(default_factory=list)
    org: str = ""                     # who the organisation is: for a transcriber's prompt
    glossary: list[str] = field(default_factory=list)   # the domain's own words, for hearing them right

    @classmethod
    def load(cls, path: str | Path | None) -> "Vocab":
        v = cls(words=dict(DEFAULT_WORDS))
        if not path:
            return v
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        v.tables = {str(k): str(x) for k, x in (d.get("tables") or {}).items()}
        v.terms = {str(k): str(x) for k, x in (d.get("terms") or {}).items()}
        v.codes = {str(k): str(x) for k, x in (d.get("codes") or {}).items()}
        v.ids = [(re.compile(i["pattern"]), str(i["say"])) for i in d.get("ids") or []]
        v.words.update({str(k): str(x) for k, x in (d.get("words") or {}).items()})
        v.hints = [str(h) for h in d.get("hints") or []]
        v.org = str(d.get("org") or "")
        v.glossary = [str(g) for g in d.get("glossary") or []]
        return v

    def vocabulary(self) -> list[str]:
        """every word and name a listener may say: for a transcriber and its corrector"""
        return list(dict.fromkeys([*self.hints, *self.glossary, *self.tables.values(), *self.terms.values(),
                                   *self.codes.values()]))

    def table(self, t: str) -> str:
        return self.tables.get(t) or words_of(t)

    def term(self, t: str) -> str:
        return self.terms.get(t) or words_of(t)


DEFAULT_WORDS = {"%": " percent", "kWh": "kilowatt hours", "MWh": "megawatt hours", "kW": "kilowatts",
                 "MW": "megawatts", "MVA": "M V A", "kV": "K V", "mph": "miles an hour", "vs": "versus",
                 "e.g.": "for example", "i.e.": "that is", "approx.": "about", "≈": "about ", "~": "about "}


def words_of(name: str) -> str:
    """customerMinutesLost, customer_minutes_lost -> customer minutes lost"""
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name.replace("_", " "))
    return re.sub(r"\s+", " ", s).strip().lower()


def say_date(y: int, m: int, d: int, year: bool = False) -> str:
    if not (1 <= m <= 12 and 1 <= d <= 31):
        return f"{y} {m} {d}"
    return f"{d} {MONTHS[m - 1]}" + (f" {y}" if year else "")


def spell(s: str) -> str:
    return " ".join(s)


def _filter(v: str, f: str, vocab: Vocab) -> str:
    if f == "int":
        return str(int(v)) if v.isdigit() else v
    if f == "code":
        return vocab.codes.get(v, spell(v))
    if f == "spell":
        return spell(v)
    if f == "date8" and len(v) == 8 and v.isdigit():
        return say_date(int(v[:4]), int(v[4:6]), int(v[6:]))
    return v


def said_once(m: re.Match, said: str) -> str:
    """an id, said - or nothing, when the words just before already say it: "feeder 3 from
    Brackenford Wychwood primary, BRK_P2_F03" needs no second "feeder 3 from Brackenford primary 2".
    """
    head = " ".join(said.split()[:2]).lower()
    before = m.string[max(0, m.start() - 80):m.start()].lower()
    first = head.split()[0] if head else ""
    if len(head.split()) < 2 or not (first.isalpha() and len(first) >= 3):     # "X B 2 8" is spelt, not said
        return said
    return "" if re.search(rf"\b{re.escape(head)}\b", before) else said


def said_once_word(m: re.Match, said: str) -> str:
    """a code's name - or nothing, when it was just said: "Amazon.com (AMZN)" is Amazon once. Only for
    a name (Amazon), not a unit (basis points), which is said every time"""
    if not said[:1].isupper():
        return said
    before = m.string[max(0, m.start() - 40):m.start()].lower()
    return "" if said.lower().removeprefix("the ") in before else said


def say_id(m: re.Match, template: str, vocab: Vocab) -> str:
    def one(x: re.Match) -> str:
        g, _, f = x.group(1).partition("|")
        return _filter(m.group(int(g)) or "", f, vocab)
    return re.sub(r"\{(\d+(?:\|\w+)?)\}", one, template)


# ------------------------------------------------------------------ making text speakable

_DATE = re.compile(r"\b(\d{4})[.-](\d{2})[.-](\d{2})(?:[DT ](\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?)?\b")
_SPAN = re.compile(r"(?<![\d.])(\d+)D(\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?\b")     # q's timespan: 0D18:51:00.000


def say_span(m: re.Match) -> str:
    """0D18:51:00 -> 18 hours 51 minutes: a duration, said as one"""
    d, h, mi = int(m[1]), int(m[2]), int(m[3])
    sec = int(m[4] or 0)
    parts = [(d, "day"), (h, "hour"), (mi, "minute")] + ([(sec, "second")] if not (d or h or mi) else [])
    said = [f"{n} {u}{'' if n == 1 else 's'}" for n, u in parts if n]
    return " ".join(said) or "no time"


_RANGE = re.compile(r"\b(\d{4})[.-](\d{2})[.-](\d{2})\s*(?:-|–|to)\s*(\d{4})[.-](\d{2})[.-](\d{2})\b")


def speakable(text: str, vocab: Vocab | None = None, year: bool = False) -> str:
    """markdown with ids and dates in it -> a sentence a text-to-speech engine says well"""
    vocab = vocab or Vocab(words=dict(DEFAULT_WORDS))
    s = text
    s = re.sub(r"```.*?```", " ", s, flags=re.S)                          # code
    s = "\n".join(ln for ln in s.splitlines() if not ln.lstrip().startswith("|"))   # tables
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)                        # links
    s = re.sub(r"\(?\b(?:receipts?|rcpt)\b[^.)\n]*\)?", "", s, flags=re.I)   # receipt citations
    s = re.sub(r"\[[A-Za-z]?\d+[A-Za-z0-9,\s-]*\]", "", s)                 # [r3], [1, 2]
    for pat, tmpl in vocab.ids:                                            # ids, before _ goes
        s = pat.sub(lambda m, t=tmpl: said_once(m, say_id(m, t, vocab)), s)
    s = re.sub(r"\(\s*[,;]?\s*\)", "", s)                                  # what an id dropped left
    s = re.sub(r",\s*(?=[,.;:)]|$)", "", s)
    s = re.sub(r"[*#>`]+|(?<!\w)_+|_+(?!\w)", "", s)                        # emphasis, headings, code
    s = re.sub(r"(?<=[A-Za-z])_(?=[A-Za-z])", " ", s)                       # a term's name, said
    s = re.sub(r"^\s*[-•]\s+", "", s, flags=re.M)                         # bullets
    s = _RANGE.sub(lambda m: f"{say_date(int(m[1]), int(m[2]), int(m[3]), year)} to "
                             f"{say_date(int(m[4]), int(m[5]), int(m[6]), year)}", s)
    s = _DATE.sub(lambda m: (f"{int(m[4])}:{m[5]} on " if m[4] else "")
                  + say_date(int(m[1]), int(m[2]), int(m[3]), year), s)
    s = _SPAN.sub(say_span, s)                                             # after dates: 2026.11.14D08:41 is a time
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)                              # 12,345 -> 12345: TTS says it
    s = re.sub(r"\b(\d+)\.0+\b", r"\1", s)                                  # 18.000 -> 18
    s = re.sub(r"\b(\d+\.\d*?[1-9])0+\b", r"\1", s)                         # 16.310 -> 16.31
    for w, said in sorted(vocab.words.items(), key=lambda x: -len(x[0])):
        if w[0].isalnum():
            s = re.sub(rf"(?<![\w.]){re.escape(w)}(?![\w])", lambda m, t=said: said_once_word(m, t), s)
        else:
            s = s.replace(w, said)
    s = re.sub(r"\s*[—–]\s*[—–]\s*", " ", s)                                 # what a dropped ticker left
    s = re.sub(r"\(\s*\)|\s+[—–-]\s*(?=[,.;:)]|$)", "", s)
    s = re.sub(r"\b([A-Za-z]+) \1\b", r"\1", s, flags=re.I)             # feeder BRK_P2_F03 -> feeder feeder 3
    s = re.sub(r"[ \t]*\n+[ \t]*", " ", s)
    s = re.sub(r"\s+([,.;:])", r"\1", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def lead_of(answer: str) -> str:
    """the part of an answer to say aloud: its first paragraph of prose - the spoken lead, when the
    agent was asked for one - never a table, a heading or code"""
    for para in re.split(r"\n\s*\n", answer.strip()):
        p = para.strip()
        if not p or p.startswith(("|", "```", "#")):
            continue
        return p
    return answer.strip()


def clip(s: str, words: int = 70) -> tuple[str, bool]:
    """at most this many words, cut at a sentence end: (text, whether it was cut)"""
    w = s.split()
    if len(w) <= words:
        return s, False
    cut = " ".join(w[:words])
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return (cut[: end + 1] if end > len(cut) // 3 else cut.rstrip(",;:") + "."), True


# ------------------------------------------------------------------ describing what agenticq is doing

_FROM = re.compile(r"\bfrom\s+([A-Za-z][A-Za-z0-9_]*)")
_ON = re.compile(r"\b(?:date|time)\s*=\s*(\d{4}\.\d{2}\.\d{2})")
_WITHIN = re.compile(r"\b(?:date|time)\s+within\s*\(?\s*(\d{4}\.\d{2}\.\d{2})\s*[; ]\s*(\d{4}\.\d{2}\.\d{2})")


def dates_in(q: str) -> str:
    """ ' for 14 November', ' from 1 September to 30 November', or '' """
    m = _WITHIN.search(q)
    if m:
        a, b = (list(map(int, x.split("."))) for x in m.groups())
        return f" from {say_date(*a)} to {say_date(*b)}" if a != b else f" for {say_date(*a)}"
    m = _ON.search(q)
    if m:
        return f" for {say_date(*map(int, m.group(1).split('.')))}"
    return ""


def joined(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


_STEP = re.compile(r"(?:^|[;\n])\s*([A-Za-z][A-Za-z0-9_]*)\s*:")


def describe_query(q: str, vocab: Vocab) -> str:
    steps = set(_STEP.findall(q))                    # a script's own steps (r1:select ...) are not tables
    tables: list[str] = []
    for t in _FROM.findall(q):
        if t in tables or t in steps or (vocab.tables and t not in vocab.tables):
            continue
        tables.append(t)
    if not tables:
        return "Running a query."
    said = [vocab.table(t) for t in tables[:3]]
    return f"Looking at {joined(said)}{dates_in(q)}."


def describe_args(args: dict) -> str:
    """a term's date arguments, said: ' for 14 November'"""
    ds = [v for v in args.values() if isinstance(v, str) and re.fullmatch(r"\d{4}[.-]\d{2}[.-]\d{2}", v)]
    if len(ds) == 2 and ds[0] != ds[1]:
        a, b = (list(map(int, re.split(r"[.-]", d))) for d in ds)
        return f" from {say_date(*a)} to {say_date(*b)}"
    if ds:
        return f" for {say_date(*map(int, re.split(r'[.-]', ds[0])))}"
    return ""


HEARTBEATS = ["Still working on it.", "Still with you - this one takes a moment.",
              "Still going.", "Still checking."]


class Narrator:
    """agenticq's events in, lines to say out. feed() each event as it arrives, tick() every
    second or so, finish() with the result. Each returns the lines to say now, possibly none."""

    def __init__(self, vocab: Vocab | None = None, *, clock: Callable[[], float] = time.monotonic,
                 gap: float = 4.0, heartbeat: float = 12.0, long_wait: float = 45.0, handoff: str = "",
                 words: int = 70, more: str = "The details are on your screen.", floor: int = 0):
        self.vocab = vocab or Vocab(words=dict(DEFAULT_WORDS))
        self.clock, self.gap, self.heartbeat, self.long_wait = clock, gap, heartbeat, long_wait
        self.handoff, self.words, self.more = handoff, words, more
        self.floor = floor                   # lines of a lower priority are not said: 2 leaves out housekeeping
        self.t0 = self.last = clock()
        self.pending: tuple[int, str] | None = None
        self.said: set[str] = set()
        self.beats = 0
        self.offered = False
        self.calls: dict[str, dict] = {}     # tool call id -> its call, for its result
        self.setbacks = 0

    # ---------------------------------------------------------------- public
    def start(self, question: str = "") -> list[Line]:
        self.t0 = self.last = self.clock()
        return [Line("ack", "On it.", question)]

    def feed(self, ev: str, data: Any) -> list[Line]:
        said = self._describe(ev, data)
        if said is None:
            return []
        prio, text = said
        if prio < self.floor:
            return []
        if text in self.said and prio < 3:
            return []
        if self.pending is None or prio >= self.pending[0]:
            self.pending = (prio, text)
        return self.tick()

    def tick(self) -> list[Line]:
        now = self.clock()
        if self.pending and now - self.last >= self.gap:
            _, text = self.pending
            self.pending = None
            self.said.add(text)
            self.last = now
            return [Line("progress", text)]
        if now - self.last >= self.heartbeat:
            self.last = now
            if self.handoff and not self.offered and now - self.t0 >= self.long_wait:
                self.offered = True
                return [Line("heartbeat", f"This one is taking a while. I'll keep at it - {self.handoff}")]
            text = HEARTBEATS[self.beats % len(HEARTBEATS)]
            self.beats += 1
            return [Line("heartbeat", text)]
        return []

    def said_now(self) -> None:
        """something was said just now, by someone else: wait a gap before the next line"""
        self.last = self.clock()

    def finish(self, result: dict) -> list[Line]:
        """the answer, said: its lead, and how many of its figures traced to the data"""
        self.pending = None
        answer = str(result.get("answer") or "").strip()
        if not answer:
            return [Line("error", "I couldn't get an answer to that one.", "")]
        raw = lead_of(answer)
        lead, cut = clip(speakable(raw, self.vocab), self.words)
        full_shown = raw.strip() != answer.strip()
        out = [Line("answer", lead + (" " + self.more if (cut or full_shown) and self.more else ""), answer)]
        c = spoken_check(answer, raw, result.get("check"), self.vocab)
        if c:
            out.append(Line("check", c, check_line(result.get("check"))))
        return out

    def failed(self, error: str) -> list[Line]:
        self.pending = None
        e = error.lower()
        if "unavailable" in e or "connect" in e or "refused connection" in e:
            return [Line("error", "I can't reach the data service right now. Try again in a minute.", error)]
        if "sign in" in e or "401" in e or "403" in e:
            return [Line("error", "The data service didn't accept who you are. Sign in again.", error)]
        return [Line("error", "Something went wrong getting that answer. It's been logged.", error)]

    # ---------------------------------------------------------------- the events
    def _describe(self, ev: str, data: Any) -> tuple[int, str] | None:
        """(priority, line) for an event worth saying, else None. 3 is a setback, 2 work on the
        data, 1 the agent's own housekeeping"""
        if ev == "status" and isinstance(data, str):
            s = data.lower()
            if s.startswith("analysing"):           # agenticq reads the policy before the model's first call
                return 1, "Checking what you're cleared to see."
            if s.startswith("synthesising"):        # each model call after a round of tools
                return 1, "Reading the results."
            if s.startswith("wrapping"):
                return 1, "Nearly there."
            if s.startswith("reviewing"):
                return 1, "Double-checking the work."
            return None
        if ev == "tool_call" and isinstance(data, dict):
            self.calls[str(data.get("id"))] = data
            return self._call(str(data.get("name") or ""), data.get("args") or {})
        if ev == "tool_result" and isinstance(data, dict):
            name = str(data.get("name") or "")
            if name not in ("query", "term", "dryrun"):
                return None
            if data.get("refused") or not data.get("ok"):
                # qsp turns a query down for its policy or for its rules: say so once, plainly, then
                # only that it is still at it - a listener needs to know it is not stuck, not each retry
                self.setbacks += 1
                if self.setbacks == 1:
                    return 3, "That query wasn't allowed as written, so I'm reworking it."
                if self.setbacks == 3:
                    return 2, "Still reworking the query."
            return None
        return None

    def _call(self, name: str, args: dict) -> tuple[int, str] | None:
        if name == "brief":
            return 1, "Checking what you're cleared to see."
        if name == "plan":
            return 1, "Working out which data answers that."
        if name == "terms":
            q = str(args.get("q") or "").strip()
            return 1, (f"Looking up how {q} is measured." if q and len(q) < 40 else "Looking up the definitions.")
        if name == "term":
            t = str(args.get("term") or "")
            a = args.get("args") if isinstance(args.get("args"), dict) else {}
            return 2, f"Working out {self.vocab.term(t)}{describe_args(a)}."
        if name == "query":
            return 2, describe_query(str(args.get("query") or ""), self.vocab)
        if name == "check":
            return 2, "Checking every figure against the data."
        return None


_STOP = {"from", "on", "in", "and", "to", "of", "the", "at", "for", "with", "was", "were", "is", "by", "a", "or"}


def figure_said(answer: str, pos: int, text: str) -> str:
    """a figure with the word that says what it is: 474 customers, feeder 3"""
    after = re.match(r"\s*([A-Za-z%]+)", answer[pos + len(text):])
    if after and after.group(1).lower() not in _STOP:
        return f"{text} {after.group(1)}"
    before = re.search(r"([A-Za-z]+)\s*$", answer[:pos])
    return f"{before.group(1)} {text}" if before and before.group(1).lower() not in _STOP else text


def spoken_check(answer: str, lead: str, check: Any, vocab: Vocab | None = None) -> str:
    """whether the figures just said trace to the data - those, not the whole answer's: a listener
    heard the lead, and its table's ids and dates are on screen with their own verdicts"""
    if not isinstance(check, dict) or not isinstance(check.get("numbers"), list):
        return check_line(check)
    start = answer.find(lead)
    if start < 0:
        return check_line(check)
    # an id's digits (a sector XB2 4, a feeder F03) are not figures: the vocabulary knows its ids
    ids = [range(m.start(), m.end()) for pat, _ in (vocab.ids if vocab else []) for m in pat.finditer(answer)]
    said = [n for n in check["numbers"] if isinstance(n, dict) and start <= int(n.get("pos", -1)) < start + len(lead)
            and not any(int(n["pos"]) in r for r in ids)]
    if not said:
        return check_line(check)
    bad = [n for n in said if n.get("verdict") not in ("matched", "derived")]
    if not bad:
        return "That figure traces to the data." if len(said) == 1 else "The figures I gave trace to the data."
    names = [speakable(figure_said(answer, int(n["pos"]), str(n["text"])), vocab) for n in bad[:3]]
    if len(bad) == len(said):
        return ("I couldn't trace " + joined(names) + " to the data: check " + ("it" if len(bad) == 1 else "them")
                + " on screen before acting on it.")
    return f"I couldn't trace {joined(names)} to the data; the rest of what I said traces. Check it on screen."


def check_line(check: Any) -> str:
    """the receipts' verdict, said: what a listener needs to trust the figures they just heard"""
    if not isinstance(check, dict):
        return ""
    s = check.get("summary") if isinstance(check.get("summary"), dict) else check
    try:
        n = int(s.get("numbers") or 0)
        ok = int(s.get("matched") or 0) + int(s.get("derived") or 0)
    except (TypeError, ValueError):
        return ""
    if n == 0:
        return ""
    if ok >= n:
        return "Every figure in that traces to the data." if n > 1 else "That figure traces to the data."
    return (f"{ok} of the {n} figures in that trace to the data; "
            "check the others on screen before acting on them.")
