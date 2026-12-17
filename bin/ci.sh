#!/usr/bin/env bash
# ci.sh - every check agenticq has, in one command: the q tests, the edge's, and the static checks.
#   bin/ci.sh            from the repository root, with q (KDB-X) on PATH, di.k4unit on QPATH
#                        (kdbx-modules), and di.qsp at QSPROOT or in qsp-mod beside this repository
#   bin/ci.sh --qsp      ...and qsp's own suites, which agenticq relies on
# Every suite runs even if one before it failed; exits 0 only if all passed.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="${PYTHON:-$ROOT/.venv/bin/python}"
fail=0
run() { local name="$1"; shift; echo "=== $name"; if "$@"; then echo "--- $name: passed"; else echo "--- $name: FAILED"; fail=1; fi; }

run "python compiles" "$PY" -m compileall -q src tests
run "ui parses" bash -c 'for f in ui/*.js; do node --check "$f" || exit 1; done'
run "config examples parse" "$PY" -c 'import glob, tomllib; [tomllib.load(open(f,"rb")) for f in ["agenticq.example.toml", *glob.glob("examples/*/agenticq.toml")]]'
run "examples compile" bash -c 'bash -n examples/run.sh && bash -n examples/api/calls.sh && "$0" -m py_compile examples/api/ask.py' "$PY"
run "q tests" q di/agenticq/bin/test.q -q
run "edge tests" "$PY" -m pytest -q tests
if [[ "${1:-}" == "--qsp" ]]; then
  QSP="${QSPROOT:-$ROOT/../qsp-mod}"
  run "qsp suites" q "$QSP/di/qsp/bin/test.q" -q
fi
exit $fail
