#!/usr/bin/env python3
"""docs/site/build.py - the documentation site for qsp and agenticq, generated from their code.

    python3 docs/site/build.py                 # reads this repository and ../qsp-mod (or QSPROOT)
    python3 -m http.server -d docs/site/dist   # then open http://localhost:8000/

Writes docs/site/dist/, a site any web server can serve, with nothing from a CDN: index.html and site.js
(from site.html), vendor/, fonts/, img/, and data.json - everything the reference is drawn from, read
from source every time so it cannot fall behind the code. agenticq's edge serves it at /docs/ with
[edge] docs = "docs/site/dist". site.html is also a page of its own, published as an artifact.

  q modules      every file of di.qsp and di.agenticq: its header comment, every top-level definition
                 (its parameters, the comment above it and the comment that opens its body, its line),
                 which are exported and under what name, and the section of the file it sits in
  qsp's api      the calls a gateway or user makes over IPC as (`.qsp.api;name;...), who may make them
  agent tools    the tools MCP clients and the agent are given, from agenticq's q (docs/site/dump.q)
  refusal codes  qsp's published codes and their kinds (dump.q)
  python         every module of the agenticq package: its docstring, its functions and classes
  routes, cli    the edge's HTTP routes and the agenticq command's subcommands
  config         every key of agenticq.example.toml, with its default and comment
  docs           the markdown documentation of both repositories, rendered in the site
  voice lab      docs/voice-lab.html, voice-lab-classic.html and investigations-lab.html, copied beside the site (scripts in .js files)
  examples       for each exported name, the q snippets in the docs that use it

q is needed for dump.q; without it the tools and codes are left out and the rest still builds.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGQ = HERE.parent.parent
QSP = Path(os.environ.get("QSPROOT") or AGQ.parent / "qsp-mod").resolve()
OUT = HERE / "dist"

DEF = re.compile(r"^([A-Za-z][\w.]*)\s*:(?!:)\s*(.*)$")
SECTION = re.compile(r"^/\s*-{6,}\s*(.*)$")
PARAMS = re.compile(r"^\{\s*\[([^\]]*)\]")


# ------------------------------------------------------------------ q

def comment_text(lines: list[str]) -> str:
    out = []
    for l in lines:
        s = l.strip()
        s = s[1:] if s.startswith("/") else s
        out.append(s[1:] if s.startswith(" ") else s)
    return "\n".join(out).strip()


def q_file(path: Path, root: Path, repo: str, modname: str) -> dict:
    """one q file: its header, sections and top-level definitions"""
    lines = path.read_text(errors="replace").split("\n")
    header: list[str] = []
    i = 0
    while i < len(lines) and (lines[i].startswith("/") or not lines[i].strip()) and not SECTION.match(lines[i]):
        if lines[i].startswith("/"):
            header.append(lines[i])
        elif header:
            break
        i += 1
    defs, section, above = [], "", []
    n = len(lines)
    j = 0
    while j < n:
        l = lines[j]
        m = SECTION.match(l)
        if m:
            section, above = m.group(1).strip(), []
            j += 1
            continue
        if l.startswith("/"):
            above.append(l)
            j += 1
            continue
        if not l.strip():
            above = []
            j += 1
            continue
        d = DEF.match(l)
        if d and not l.startswith((" ", "\t")):
            name, rhs = d.group(1), d.group(2)
            if name in ("export",) or rhs.startswith("use`"):
                above = []
                j += 1
                continue
            body_doc: list[str] = []
            kind, params, src = "value", [], [l]
            if rhs.startswith("{"):
                kind = "function"
                pm = PARAMS.match(rhs)
                params = [p.strip() for p in pm.group(1).split(";")] if pm else []
                if not pm:
                    params = [v for v in ("x", "y", "z") if re.search(rf"\b{v}\b", rhs)] or []
                # the body: up to the line that closes it, at column 0 or 2 ("  };")
                k = j + 1
                if not re.search(r"\}\s*;?\s*(/.*)?$", rhs) or rhs.count("{") > rhs.count("}"):
                    while k < n and not re.match(r"^\s{0,2}\}", lines[k]):
                        k += 1
                    src = lines[j:k + 1]
                    for b in lines[j + 1:k]:
                        if b.strip().startswith("/"):
                            body_doc.append(b)
                        else:
                            break
                    j = k
            else:
                # a value: its first line, and the lines continuing it
                k = j + 1
                while k < n and lines[k].startswith((" ", "\t")) and lines[k].strip():
                    k += 1
                src = lines[j:k]
                j = k - 1
            text = "\n".join(src)
            defs.append({"name": name, "kind": kind, "params": params, "line": None,
                         "doc": comment_text(above), "bodydoc": comment_text(body_doc), "section": section,
                         "src": text if len(text) < 2400 else text[:2400] + "\n  ..."})
            above = []
        else:
            above = []
        j += 1
    return {"id": f"{repo}:{path.relative_to(root)}", "repo": repo, "lang": "q", "module": modname,
            "path": str(path.relative_to(root)), "lines": n, "summary": comment_text(header), "defs": defs}


def fix_lines(mod: dict, path: Path) -> None:
    """the line each definition starts on, found again plainly"""
    lines = path.read_text(errors="replace").split("\n")
    seen: dict[str, int] = {}
    for d in mod["defs"]:
        start = seen.get(d["name"], 0)
        for k in range(start, len(lines)):
            if re.match(rf"^{re.escape(d['name'])}\s*:", lines[k]):
                d["line"] = k + 1
                seen[d["name"]] = k + 1
                break


EXPORT = re.compile(r"^export\s*:\s*\(\[(.*?)\]\)\s*;", re.S | re.M)


def q_exports(path: Path) -> list[dict]:
    """export:([...]): each public name, the internal name it is, and the comment group it is under"""
    m = EXPORT.search(path.read_text(errors="replace"))
    if not m:
        return []
    out, group = [], ""
    for raw in m.group(1).split("\n"):
        s = raw.strip()
        if s.startswith("/"):
            group = comment_text([s])
            continue
        for item in [x.strip() for x in s.split(";") if x.strip()]:
            if ":" in item:
                pub, internal = item.split(":", 1)
            else:
                pub, internal = item, item
            out.append({"name": pub.strip(), "internal": internal.strip(), "group": group})
    return out


def q_aliases(path: Path) -> dict[str, str]:
    """alias -> module, from alias:use`..x.y / use`.x.y / use`di.x"""
    out = {}
    for m in re.finditer(r"^(\w+)\s*:\s*use`([\w.]+)", path.read_text(errors="replace"), re.M):
        out[m.group(1)] = m.group(2)
    return out


def q_repo(root: Path, base: str, repo: str) -> list[dict]:
    """every q file of the module di/<base> under root, as modules"""
    top = root / "di" / base
    mods = []
    for p in sorted(top.rglob("*.q")):
        rel = p.relative_to(top)
        if any(part in ("examples", "test", "harden", "ci-output") for part in rel.parts) or rel.name == "test.q":
            continue
        parts = list(rel.with_suffix("").parts)
        if parts and parts[-1] == "init":
            parts = parts[:-1]
        kind = "script" if parts and parts[0] == "bin" or rel.name in ("exec.q", "mcp.q") else "module"
        modname = "di." + base + ("." + ".".join(parts) if parts else "")
        m = q_file(p, root, repo, modname)
        fix_lines(m, p)
        m["kind"] = kind
        m["exports"] = q_exports(p)
        m["aliases"] = q_aliases(p)
        mods.append(m)
    # mark each exported definition, resolving alias.fn through the file's imports
    bypath = {m["module"]: m for m in mods}
    for m in mods:
        names = {d["name"]: d for d in m["defs"]}
        for e in m["exports"]:
            target, tname = m, e["internal"]
            if "." in tname:
                alias, fn = tname.split(".", 1)
                use = m["aliases"].get(alias, "")
                mod = None
                if use.startswith(".."):
                    mod = "di." + base + "." + use[2:]
                elif use.startswith("."):
                    mod = m["module"] + use if m["module"].count(".") == 1 else "di." + base + use
                target, tname = bypath.get(mod or ""), fn
            e["from"] = target["module"] if target else ""
            if target:
                for d in target["defs"]:
                    if d["name"] == tname:
                        e["line"] = d["line"]
                        e["path"] = target["path"]
                        e["params"] = d["params"]
                        e["kind"] = d["kind"]
                        e["doc"] = d["doc"] or d["bodydoc"]
                        d.setdefault("exportedas", []).append(f"{m['module']}.{e['name']}")
                        break
            if e["name"] in names and target is m:
                names[e["name"]]["exported"] = True
    return mods


API_NOTES = {
    "version": "qsp's version, and the api's: what this server speaks",
    "primer": "qsp's primer, as markdown: the rules of q under qsp, for a model writing queries",
    "access": "what the user may read: each table's columns and row filter",
    "explain": "the query as qsp would run it for the user: the rewrite, with row filters and columns in place",
    "history": "the user's last n queries: what was asked, what ran, the decision and the receipt",
    "reloadkeys": "read the receipt keys from disk again, after a key is added or rotated",
    "finalize": "an executor's attested result for a sealed plan, turned into a receipt and an audit record",
    "locate": "where in a refused query q's own error is, evaluated where the data is",
}


def qsp_api(root: Path) -> list[dict]:
    """the calls over IPC: (`.qsp.api;name;...) - their arguments, who may make them, what each does"""
    src = (root / "di/qsp/init.q").read_text()
    def syms(name: str) -> list[str]:
        m = re.search(rf"^{name}:`([\w`]+);", src, re.M)
        return m.group(1).split("`") if m else []
    names, gw, usr = syms("apinames"), set(syms("apigwonly")), set(syms("apiuser"))
    m = re.search(r"^apinargs:apinames!([\d ]+);", src, re.M)
    nargs = [int(x) for x in m.group(1).split()] if m else [0] * len(names)
    m = re.search(r"^apifns:apinames!\((.*?)\);\n", src, re.S | re.M)
    fns = re.findall(r"\{\[p;u;a;f\]\s*(.*?)\}(?=;|$)", m.group(1), re.S) if m else []
    out = []
    for i, n in enumerate(names):
        body = fns[i].strip() if i < len(fns) else ""
        called = [c for c in re.findall(r"(api\w+|api\.\w+|\b(?:termquery|planr|finalizer|failplan|estate|sources|reloadkeys|codes\.table)\b)", body)
                  if c != "api.encode"]
        c = called[0] if called else ""
        mod, fn = ("di.qsp.api", c[4:]) if c.startswith("api.") else ("di.qsp.core.codes", "table") if c == "codes.table" else ("di.qsp", c)
        out.append({"name": n, "nargs": nargs[i] if i < len(nargs) else 0, "gatewayonly": n in gw,
                    "names_user": n in usr, "impl": body, "calls": c, "module": mod, "fn": fn, "note": API_NOTES.get(n, "")})
    return out


# ------------------------------------------------------------------ python

def py_doc(node) -> str:
    return (ast.get_docstring(node) or "").strip()


def py_comments_above(lines: list[str], lineno: int) -> str:
    out = []
    k = lineno - 2
    while k >= 0 and lines[k].strip().startswith("#"):
        out.insert(0, lines[k].strip()[1:].strip())
        k -= 1
    return "\n".join(out)


def py_sig(node) -> str:
    try:
        return ast.unparse(node.args)
    except Exception:
        return ""


def py_repo(root: Path) -> list[dict]:
    pkg = root / "src" / "agenticq"
    mods = []
    for p in sorted(pkg.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        text = p.read_text()
        lines = text.split("\n")
        tree = ast.parse(text)
        defs = []
        for node in tree.body:
            seg = ast.get_source_segment(text, node) or ""
            seg = seg if len(seg) < 3000 else seg[:3000] + "\n    ..."
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                defs.append({"name": node.name, "kind": "async function" if isinstance(node, ast.AsyncFunctionDef) else "function",
                             "params": py_sig(node), "line": node.lineno, "doc": py_doc(node) or py_comments_above(lines, node.lineno),
                             "returns": ast.unparse(node.returns) if node.returns else "", "src": seg})
            elif isinstance(node, ast.ClassDef):
                methods = []
                for b in node.body:
                    if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) and (not b.name.startswith("_") or b.name == "__init__"):
                        methods.append({"name": b.name, "params": py_sig(b), "line": b.lineno,
                                        "doc": py_doc(b) or py_comments_above(lines, b.lineno),
                                        "async": isinstance(b, ast.AsyncFunctionDef)})
                defs.append({"name": node.name, "kind": "class", "params": ", ".join(ast.unparse(x) for x in node.bases),
                             "line": node.lineno, "doc": py_doc(node) or py_comments_above(lines, node.lineno), "methods": methods,
                             "src": seg})
        rel = p.relative_to(root)
        modname = ".".join(p.relative_to(root / "src").with_suffix("").parts).replace(".__init__", "")
        mods.append({"id": f"agenticq:{rel}", "repo": "agenticq", "lang": "python", "kind": "module", "module": modname,
                     "path": str(rel), "lines": len(lines), "summary": py_doc(tree), "defs": defs})
    return mods


ROUTE_NOTES = {
    "/healthz": "Whether the core and qsp answer, and whether the model gateway is stuck: 200 when all is well, 503 when not.",
    "/metrics": "Prometheus text, from this machine only: calls and their seconds, agent turns and their seconds, model requests and tokens.",
    "/api/agent": "Ask the agent a question as the signed-in user: the answer, its receipts and the check of its numbers as JSON, or every step as server-sent events (Accept: text/event-stream).",
    "/.well-known/oauth-protected-resource": "OAuth protected-resource metadata, so MCP clients find the OIDC issuer to sign in with.",
    "/info": "Who you are signed in as, the tools, the models on offer, the version, and whether you can sign out.",
    "/files/{path:path}": "Download a file from the signed-in user's workspace: a saved result.",
    "/api": "The JSON api: {call, args} in the body. Every agenticq call, as the signed-in user.",
    "/api/{call}": "The JSON api: one call by name, its arguments as the JSON body - brief, query, estimate, check ...",
    "/mcp": "MCP over streamable HTTP (the official SDK): the same tools as the agent, for Claude Code, Claude Desktop or any MCP client.",
    "/docs": "This documentation site, when [edge] docs names a built one: served without sign-in.",
    "/": "The browser chat: the page (static files from ui/), and on the same path its websocket - one channel per tab for the agent's events.",
}


# the files the edge's routes are declared in, and the files their handlers are in: app.py's own, the voice's
# (voice.routes(), with --voice), the desk's (desk.endpoint) and the findings' (findings.endpoint)
ROUTE_FILES = ["src/agenticq/edge/app.py", "src/agenticq/edge/voice.py"]
HANDLER_FILES = ROUTE_FILES + ["src/agenticq/edge/desk.py", "src/agenticq/edge/findings.py"]
ROUTE_WHEN = {"src/agenticq/edge/voice.py": "With voice on ([voice] enabled). "}


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def routes(root: Path) -> list[dict]:
    """the edge's routes, each with the handler's docstring or the comment above it"""
    funcs, owned = {}, {}
    for f in HANDLER_FILES:
        text = (root / f).read_text()
        lines = text.split("\n")
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                doc = py_doc(node) or py_comments_above(lines, node.lineno)
                text_ = "\n".join(l for l in doc.split("\n") if not l.startswith("---")).strip()
                funcs.setdefault(node.name, text_)
                # desk.endpoint and findings.endpoint share a name: keep each by its file's stem too
                owned.setdefault((Path(f).stem, node.name), text_)
    app = (root / ROUTE_FILES[0]).read_text()
    om = re.search(r"^OPEN = \{(.*?)\}", app, re.M)
    open_ = set(re.findall(r'"([^"]+)"', om.group(1))) if om else set()
    out = []
    for f in ROUTE_FILES:
        text = (root / f).read_text()
        found = []
        for m in re.finditer(r'(Route|WebSocketRoute|Mount)\("([^"]+)",\s*([\w.()]+(?:\([^)]*\))?)(?:,\s*methods=\[([^\]]*)\])?', text):
            kind, path, handler, methods = m.groups()
            # the handler's own name: desk.endpoint -> endpoint, self.call -> call, ASGI(mcp.asgi) -> asgi
            h = re.sub(r"\W.*", "", handler.replace("ASGI(", "").split("(")[0].split(".")[-1] if "." in handler else handler.replace("ASGI(", ""))
            found.append({"path": path, "kind": "websocket" if kind == "WebSocketRoute" else ("static" if kind == "Mount" else "http"),
                          "methods": [x.strip().strip('"') for x in methods.split(",")] if methods else (["GET"] if kind == "Route" else []),
                          "handler": h, "doc": ROUTE_WHEN.get(f, "") + cap(owned.get((handler.split(".")[0], h), "")
                                                                            or funcs.get(h, "") or ROUTE_NOTES.get(path, "")),
                          "open": path in open_})
        # the voice's routes sit where app.py splices them in (*voice.routes()), after the desk's
        at = next((i + 1 for i, r in enumerate(out) if r["path"] == "/api/desk"), len(out))
        out[at:at] = found
    return out


def cli(root: Path) -> list[dict]:
    p = root / "src/agenticq/cli.py"
    text = p.read_text()
    lines = text.split("\n")
    tree = ast.parse(text)
    out = []
    m = re.search(r"^COMMANDS = \{(.*?)\}", text, re.M | re.S)
    cmds = dict(re.findall(r'"(\w+)":\s*(\w+)', m.group(1))) if m else {}
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for name, fn in cmds.items():
        node = funcs.get(fn)
        doc = (py_doc(node) or py_comments_above(lines, node.lineno)) if node else ""
        um = re.search(rf"^\s+agenticq {name}\s+(.*)$", py_doc(tree), re.M)
        usage = um.group(1).strip() if um else ""
        if not doc and usage:
            parts = re.split(r"\s{3,}", usage)
            doc, usage = parts[-1], (parts[0] if len(parts) > 1 else "")
        flags = []
        if node:
            seg = ast.get_source_segment(text, node) or ""
            for a in re.finditer(r'add_argument\("([^"]+)"(?:,\s*"([^"]+)")?[^)]*?help="([^"]*)"', seg):
                flags.append({"flag": a.group(1) + (", " + a.group(2) if a.group(2) else ""), "help": a.group(3)})
        out.append({"name": name, "usage": usage, "doc": doc, "flags": flags})
    return out, py_doc(tree)


def edge_flags(root: Path) -> list[dict]:
    """agenticq edge's own flags (agenticq edge --help)"""
    text = (root / "src/agenticq/edge/config.py").read_text()
    out = []
    for a in re.finditer(r'^\s+a\("(--[\w-]+)"(.*)\)\s*$', text, re.M):
        h = re.search(r'help="([^"]*)"', a.group(2))
        dflt = re.search(r'default=([^,]+)', a.group(2))
        out.append({"flag": a.group(1), "help": h.group(1) if h else "", "default": dflt.group(1).strip() if dflt else ""})
    return out


def config(root: Path) -> list[dict]:
    """agenticq.example.toml: each section, its comment, each key with its default and comment"""
    out, cur, pending = [], None, []
    for raw in (root / "agenticq.example.toml").read_text().split("\n"):
        s = raw.rstrip()
        m = re.match(r"^\[([\w.]+)\]", s)
        if m:
            cur = {"section": m.group(1), "doc": "", "keys": []}
            out.append(cur)
            pending = []
            continue
        if cur is None:
            continue
        km = re.match(r"^(#\s*)?([\w]+)\s*=\s*(.*?)(?:\s+#\s?(.*))?$", s)
        if km and not (km.group(1) and not re.match(r"^[\w]+\s*=", s.lstrip("# "))):
            commented = bool(km.group(1))
            val, com = km.group(3).strip(), (km.group(4) or "").strip()
            if commented and km.group(2)[0].isupper():
                continue
            cur["keys"].append({"key": km.group(2), "default": val, "doc": com, "optional": commented})
            continue
        cm = re.match(r"^\s*#\s?(.*)$", s)
        if cm:
            if cur["keys"] and raw.startswith(" "):
                cur["keys"][-1]["doc"] += " " + cm.group(1).strip()
            elif not cur["keys"]:
                cur["doc"] += ("\n" if cur["doc"] else "") + cm.group(1)
    return out


# ------------------------------------------------------------------ docs and examples

DOCS = [
    ("qsp", QSP, ["README.md", "di/qsp/qsp.md", "di/qsp/docs/README.md", "di/qsp/docs/concepts.md", "di/qsp/docs/setup.md",
                  "di/qsp/docs/estate.md", "di/qsp/docs/gateway.md", "di/qsp/docs/time.md", "di/qsp/docs/ui.md",
                  "di/qsp/docs/internals.md", "di/qsp/docs/security-review.md", "di/qsp/docs/testing.md",
                  "di/qsp/docs/history.md", "di/qsp/api/primer.md", "di/qsp/mcp/README.md", "di/qsp/skill/qsp/SKILL.md",
                  "di/qsp/examples/equities/README.md", "di/qsp/examples/windfleet/README.md",
                  "di/qsp/examples/ticker/README.md", "di/qsp/examples/agents/README.md",
                  "di/qsp/examples/agents/claude/README.md", "di/qsp/examples/agents/eval/README.md",
                  "di/qsp/examples/agents/eval/results.md", "di/qsp/CHANGELOG.md"]),
    ("agenticq", AGQ, ["README.md", "docs/plug-in.md", "docs/architecture.md", "docs/design-note.md", "docs/operations.md",
                       "docs/development.md", "docs/investigations.md", "docs/investigations-internals.md", "di/agenticq/agenticq.md", "di/agenticq/primer.md", "ui/README.md",
                       "examples/README.md", "examples/equities/README.md", "examples/windfleet/README.md",
                       "examples/ticker/README.md", "examples/gridops/README.md", "examples/largeequities/README.md",
                       "examples/teams/README.md",
                       "examples/api/README.md", "examples/production/README.md",
                       "agents/README.md", "agents/AGENTS.md", "agents/.claude/skills/agenticq/SKILL.md",
                       "agents/.claude/skills/agenticq/refusals.md", "agents/guidance/equities.md",
                       "agents/guidance/windfleet.md", "agents/guidance/ticker.md", "agents/guidance/gridops.md",
                       "src/agenticq/agent/prompts/critic.md", "src/agenticq/agent/prompts/presenter.md",
                       "eval/README.md", "docs/demo/comparison.md", "docs/demo/showcase.md", "CHANGELOG.md"]),
]


def docs() -> list[dict]:
    out = []
    for repo, root, files in DOCS:
        for f in files:
            p = root / f
            if not p.exists():
                continue
            md = p.read_text(errors="replace")
            t = re.search(r"^#\s+(.+)$", md, re.M)
            out.append({"id": f"{repo}:{f}", "repo": repo, "path": f, "title": t.group(1).strip() if t else f,
                        "md": md, "lines": md.count("\n") + 1,
                        "headings": [h.strip() for h in re.findall(r"^#{2,3}\s+(.+)$", md, re.M)]})
    return out


FENCE = re.compile(r"```(\w*)\n(.*?)```", re.S)


def examples(docs_: list[dict], names: dict[str, list[str]]) -> dict[str, list[dict]]:
    """for each key, the q snippets in the docs whose text matches one of its patterns"""
    blocks = []
    for d in docs_:
        for m in FENCE.finditer(d["md"]):
            lang, code = m.group(1), m.group(2).strip()
            if lang in ("q", "", "k") and 0 < len(code) < 1800:
                blocks.append((d["id"], code))
    out = {}
    for key, pats in names.items():
        rx = re.compile("|".join(pats))
        hits, seen = [], set()
        for doc, code in blocks:
            if rx.search(code) and code not in seen:
                # keep the lines around the match: at most 14
                ls = code.split("\n")
                idx = next(i for i, l in enumerate(ls) if rx.search(l)) if any(rx.search(l) for l in ls) else 0
                lo = max(0, idx - 4)
                snippet = "\n".join(ls[lo:lo + 14])
                seen.add(code)
                hits.append({"doc": doc, "code": snippet})
            if len(hits) >= 3:
                break
        if hits:
            out[key] = hits
    return out


# ------------------------------------------------------------------ assemble

def git(root: Path) -> dict:
    def run(*a):
        try:
            return subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, timeout=10).stdout.strip()
        except Exception:
            return ""
    return {"commit": run("rev-parse", "--short", "HEAD"), "dirty": bool(run("status", "--porcelain")),
            "date": run("log", "-1", "--format=%cs")}


def dump() -> dict:
    if not shutil.which("q"):
        print("build.py: no q on PATH - tools and refusal codes left out", file=sys.stderr)
        return {}
    env = {**os.environ, "QSPROOT": str(QSP)}
    try:
        r = subprocess.run(["q", str(HERE / "dump.q"), "-q"], cwd=AGQ, capture_output=True, text=True, timeout=60, env=env)
        return json.loads(r.stdout.strip().split("\n")[-1])
    except Exception as e:
        print(f"build.py: dump.q failed ({e}) - tools and refusal codes left out", file=sys.stderr)
        return {}


def codes_doc(root: Path) -> tuple[dict[str, list[str]], str]:
    """each refusal code's message patterns, from core/codes.q's table, and the file's header"""
    p = root / "di/qsp/core/codes.q"
    out: dict[str, list[str]] = {}
    text = p.read_text() if p.exists() else ""
    for m in re.finditer(r'^\s*\(`([a-z]+\.[a-z]+);\s*`\w+;\s*`\w+;\s*"((?:[^"\\]|\\.)*)"', text, re.M):
        out.setdefault(m.group(1), []).append(m.group(2))
    head = comment_text([l for l in text.split("\n")[:20] if l.startswith("/")])
    return out, head


IMAGES = [("qsp", QSP, "di/qsp/docs/img"), ("agenticq", AGQ, "docs/demo/img"), ("agenticq", AGQ, "docs")]
SKIP = {".git", ".venv", "node_modules", "build", "dist", "ci-output", "runs", "__pycache__", "vendor", "fonts",
        "largeequitiesdb", "equitiesdb", "windfleetdb", "hdb", "egg-info"}
LANGS = {".q": "q", ".py": "Python", ".js": "JavaScript", ".css": "CSS", ".html": "HTML", ".md": "Markdown", ".sh": "shell"}


def images() -> list[str]:
    """the screenshots the docs show, copied beside the site as img/<repo>/<path>"""
    out = []
    for repo, root, rel in IMAGES:
        src = root / rel
        if not src.is_dir():
            continue
        for f in sorted(src.iterdir()):
            if f.suffix.lower() in (".png", ".webp", ".svg", ".jpg"):
                dst = OUT / "img" / repo / rel / f.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(f, dst)
                out.append(f"img/{repo}/{rel}/{f.name}")
    return out


def stats(root: Path) -> dict[str, dict[str, int]]:
    """lines and files by language, the generated and vendored left out"""
    out: dict[str, dict[str, int]] = {}
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix not in LANGS or any(part in SKIP or part.endswith(".egg-info") for part in p.relative_to(root).parts):
            continue
        if p.stat().st_size > 400_000:
            continue
        lang = LANGS[p.suffix]
        s = out.setdefault(lang, {"files": 0, "lines": 0})
        s["files"] += 1
        s["lines"] += p.read_text(errors="replace").count("\n")
    return out


def version(p: Path) -> str:
    try:
        return p.read_text().strip()
    except Exception:
        return ""


def hosted() -> None:
    """dist/index.html: the page as a host serves it - a whole document, its script in site.js, marked and
    DOMPurify from vendor/, the fonts from agenticq's ui/fonts - so it needs no CDN and passes a strict CSP
    (default-src 'self'), as agenticq's edge sends at /docs/. site.html itself stays the artifact's page"""
    page = (HERE / "site.html").read_text()
    *_, script = re.findall(r"<script>\n(.*?)\n</script>", page, re.S)
    (OUT / "site.js").write_text(script)
    page = page.replace("<script>\n" + script + "\n</script>", '<script src="site.js"></script>')
    page = re.sub(r'<script src="https://cdnjs[^"]*/(marked|purify)\.min\.js"></script>',
                  lambda m: f'<script src="vendor/{m.group(1)}.min.js"></script>', page)
    page = re.sub(r'<link rel="preconnect"[^>]*>\n<link href="https://fonts\.googleapis[^>]*>',
                  '<style>@font-face{font-family:Inter;src:url(fonts/inter-var.woff2) format("woff2");font-weight:100 900;font-display:swap}'
                  '@font-face{font-family:"JetBrains Mono";src:url(fonts/jetbrains-mono-var.woff2) format("woff2");font-weight:100 800;font-display:swap}</style>', page)
    assert "cdnjs" not in page and "googleapis" not in page and "<script>" not in page, "a CDN or inline script is left in index.html"
    shutil.copytree(HERE / "vendor", OUT / "vendor")
    (OUT / "fonts").mkdir()
    for f in ("inter-var.woff2", "jetbrains-mono-var.woff2"):
        shutil.copy(AGQ / "ui/fonts" / f, OUT / "fonts" / f)
    (OUT / "index.html").write_text('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
                                    '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
                                    + page + "\n</html>\n")


def lab() -> bool:
    """dist/voice-lab.html: docs/voice-lab.html, the hands-on guide to a call (the Windfleet
    investigation), and beside it voice-lab-classic.html, the earlier ticker guide it links to, as the
    edge can serve them - each one's script moved to a .js file of its own, so they pass the same CSP
    as the site (no inline script)"""
    if not (AGQ / "docs/voice-lab.html").exists():
        return False
    for stem in ("voice-lab", "voice-lab-classic", "investigations-lab"):
        src = AGQ / f"docs/{stem}.html"
        if not src.exists():
            continue
        page = src.read_text()
        scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
        for i, js in enumerate(scripts):
            name = f"{stem}.js" if i == 0 else f"{stem}-{i}.js"
            (OUT / name).write_text(js)
            page = page.replace(f"<script>{js}</script>", f'<script src="{name}"></script>', 1)
        assert "<script>" not in page, f"an inline script is left in {stem}.html"
        (OUT / f"{stem}.html").write_text(page)
    return True


def main() -> None:
    if not (QSP / "di/qsp/init.q").exists():
        sys.exit(f"build.py: no qsp at {QSP}: set QSPROOT to the repository holding di/qsp")
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    qmods = q_repo(QSP, "qsp", "qsp") + q_repo(AGQ, "agenticq", "agenticq")
    pmods = py_repo(AGQ)
    d = dump()
    cmds, clidoc = cli(AGQ)
    docs_ = docs()
    # the names to find examples for: qsp's exports (qsp.name), its api calls, agenticq's exports
    pats: dict[str, list[str]] = {}
    for m in qmods:
        for e in m.get("exports", []):
            n = re.escape(e["name"])
            if m["module"] == "di.qsp":
                pats[f"di.qsp.{e['name']}"] = [rf"\bqsp\.{n}\b"]
            elif m["module"] == "di.agenticq":
                pats[f"di.agenticq.{e['name']}"] = [rf"\bagq\.{n}\b", rf"\.agq\.{n}\b"]
    api = qsp_api(QSP)
    for a in api:
        pats[f"api.{a['name']}"] = [rf"`\.qsp\.api;`{re.escape(a['name'])}\b"]
    pats["api.execasr"] = [r"`\.qsp\.execasr\b"]
    codes = d.get("codes", [])
    cdoc, chead = codes_doc(QSP)
    rules = {r.get("id"): r for r in d.get("rules", [])}
    for c in codes:
        c["patterns"] = cdoc.get(c["code"], [])
        c["rule"] = c["code"].split(".")[0] if c["code"].split(".")[0] in rules else ""
    data = {
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "repos": {"qsp": {"version": version(QSP / "di/qsp/VERSION"), **git(QSP), "stats": stats(QSP)},
                  "agenticq": {"version": version(AGQ / "di/agenticq/VERSION"), **git(AGQ), "stats": stats(AGQ)}},
        "images": images(),
        "modules": qmods + pmods,
        "api": api,
        "tools": d.get("tools", []),
        "codes": codes,
        "codesdoc": chead,
        "rules": d.get("rules", []),
        "routes": routes(AGQ),
        "cli": {"doc": clidoc, "commands": cmds, "edgeflags": edge_flags(AGQ)},
        "config": config(AGQ),
        "docs": docs_,
        "examples": examples(docs_, pats),
    }
    (OUT / "data.json").write_text(json.dumps(data, separators=(",", ":")))
    hosted()
    has_lab = lab()
    nq = sum(len(m["defs"]) for m in qmods)
    np_ = sum(len(m["defs"]) for m in pmods)
    print(f"docs/site/dist: {len(qmods)} q files ({nq} definitions), {len(pmods)} python modules ({np_}), "
          f"{len(api)} api calls, {len(data['tools'])} tools, {len(codes)} codes, {len(data['routes'])} routes, "
          f"{len(docs_)} docs{' and the voice lab' if has_lab else ''}, examples for {len(data['examples'])} names; "
          f"data.json {(OUT / 'data.json').stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
