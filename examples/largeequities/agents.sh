#!/usr/bin/env bash
# examples/largeequities/agents.sh [MODEL ...] - agents at scale: qsp's surveillance question set, asked
# by an agent of each model through the agents' edge, then compared side by side - what each
# answered, refused, and could trace to the data, what it cost and how long it took.
#   examples/largeequities/agents.sh                          gpt-5.4-mini and gpt-5.4, six questions
#   examples/largeequities/agents.sh gpt-5.5 gpt-5.6-luna     those models
#   QUESTIONS=22 examples/largeequities/agents.sh gpt-5.5     every question
# Needs examples/run.sh largeequities running (its agents' edge, on 8184). Each question is asked as
# its persona (llmu2): the agent names the person in X-Agent-User, and qsp polices it as that person.
# A model from a models file (OpenRouter's, say) needs that file in [models] file of agenticq.toml.
# The runs are kept in ~/.agenticq/examples/largeequities/runs; qsp-mod's
# di/qsp/examples/agents/eval/agenticq/ has the scorers that grade them against the true answers.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
QSP="${QSPROOT:-$ROOT/../qsp-mod}"
PORT="${AGENTS_PORT:-8184}"
SET="${QUESTION_SET:-$QSP/di/qsp/examples/agents/eval/questions-surveillance.json}"
N="${QUESTIONS:-6}"
MODELS=("$@"); [[ ${#MODELS[@]} -gt 0 ]] || MODELS=(gpt-5.4-mini gpt-5.4)
die() { echo "agents.sh: $*" >&2; exit 1; }
[[ -f "$SET" ]] || die "no question set at $SET: set QUESTION_SET"
(exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null || die "nothing on $PORT: start examples/run.sh largeequities first"
OUT="$HOME/.agenticq/examples/largeequities/runs/$(date +%Y%m%d-%H%M%S)"
mapfile -t IDS < <("$ROOT/.venv/bin/python" -c 'import json, sys; print("\n".join(q["id"] for q in json.load(open(sys.argv[1]))[:int(sys.argv[2])]))' "$SET" "$N")
echo "${#IDS[@]} questions x ${#MODELS[@]} models -> $OUT"
for m in "${MODELS[@]}"; do
  echo; echo "== $m"
  "$ROOT/.venv/bin/agenticq" eval --url "http://localhost:$PORT" --header X-Agent-User --mode single \
    --input "$SET" --outdir "$OUT/$m" --model "$m" "${IDS[@]}" || echo "($m stopped early)"
done
echo
"$ROOT/.venv/bin/python" "$ROOT/examples/largeequities/compare.py" "$OUT"
