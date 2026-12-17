#!/usr/bin/env bash
# examples/run.sh NAME - one of agenticq's examples, running: a qsp server on its data, then agenticq
# Each shows a different way to put qsp and agenticq together:
#   examples/run.sh equities        the quick start: qsp's own example in one process. The chat, and
#                                   the same desk from Claude Code (MCP) and from programs (api/)
#   examples/run.sh windfleet       your data and your policy: qsp loads a database and a policy
#                                   folder (-db -policy), in one process
#   examples/run.sh gridops         your data stays where it is: a plain kdb process holds it, qsp in
#                                   front holds only the policy (-gw) and caches results. And voice
#                                   (builds its 7GB HDB once)
#   examples/run.sh ticker          an estate: qsp's compiler plans each query across the tick stack's
#                                   RDBs, HDB and reference process; the estate's gateway runs the plans
#   examples/run.sh largeequities   agents at scale: a second edge, for agents that say who they act
#                                   for in a header, and models compared on a question set (agents.sh)
#
# Every example is laid out the same way:
#   examples/NAME/agenticq.toml     the configuration - ports, qsp's address, where things are kept.
#                                   This script reads it: change it there, not here
#   examples/NAME/README.md         the data, who sees what, and questions to ask
#   ~/.agenticq/examples/NAME/      users.txt (the logins: the people, password demo, and the qsp and
#                                   edge logins, random), store/, workspaces/, qsp.log - and db/ when
#                                   the example builds its data
#
# Ctrl-C stops everything it started. Needs q (KDB-X) on PATH, qsp-mod (QSPROOT, or beside this
# repository), agenticq installed in .venv (README.md), and a model: OPENAI_API_KEY, or [models] file
# in the example's agenticq.toml. With OPENAI_API_KEY set, the chat can talk too ([voice]).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NAME="${1:-}"
EX="$ROOT/examples/$NAME"
CFG="$EX/agenticq.toml"
PY="$ROOT/.venv/bin/python"
die() { echo "examples/run.sh: $*" >&2; exit 1; }
up() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
examples() { for d in "$ROOT"/examples/*/; do [[ -f "$d/agenticq.toml" && -f "$d/README.md" && "$d" != */production/ && "$d" != */teams/ ]] && basename "$d"; done | tr '\n' ' '; }
[[ -n "$NAME" && -f "$CFG" ]] || die "give an example: $(examples)"
QSP="${QSPROOT:-$ROOT/../qsp-mod}"
[[ -f "$QSP/di/qsp/bin/serve.q" ]] || die "no qsp-mod at $QSP: set QSPROOT to the repository holding di/qsp"
command -v q >/dev/null || die "no q (KDB-X) on PATH"
[[ -x "$ROOT/.venv/bin/agenticq" ]] || die "agenticq is not installed: uv venv -p 3.12 .venv && uv pip install -p .venv/bin/python -e ."

# what the example's agenticq.toml says: the one place each of these is set
eval "$("$PY" - "$CFG" <<'PY'
import os, shlex, sys, tomllib
c = tomllib.load(open(sys.argv[1], "rb"))
q, core, e, a = (c.get(k, {}) for k in ("qsp", "core", "edge", "auth"))
x = lambda p: os.path.expanduser(str(p)) if p else ""
addr = str(q.get("address", "localhost:5100"))
for k, v in {"QSP_PORT": addr.rsplit(":", 1)[-1], "QSP_LOGIN": q.get("login", "agq"), "USERS": x(core.get("users")),
             "AUTH_USERS": x(a.get("users_file")), "STORE": x(core.get("store")), "WORKSPACE": x(core.get("workspace")),
             "CORE_PORT": core.get("port", 8090), "EDGE_PORT": e.get("port", 8080), "EDGE_LOGIN": e.get("login", "edge"),
             "CFG_DOCS": e.get("docs", "")}.items():
    print(f"{k}={shlex.quote(str(v))}")
PY
)"
DIR="$HOME/.agenticq/examples/$NAME"
[[ -n "$USERS" ]] || die "$CFG: [core] users is not set: it should be \"~/.agenticq/examples/$NAME/users.txt\""
[[ -z "$AUTH_USERS" || "$AUTH_USERS" == "$USERS" ]] || die "$CFG: [core] users and [auth] users_file name different files: they are one file, the logins ($USERS)"

# what each example serves: its people, what qsp serves, and how it is put together
DATA_ARGS=(); AGENT_PORT=""
case "$NAME" in
  equities)
    PEOPLE="quant1 llm1 sales_na sales_emea cash_head etf_head compliance1"
    DB="$DIR/db"
    if [[ ! -d "$DB" ]]; then
      mkdir -p "$DIR" && chmod 700 "$DIR"
      q "$QSP/di/qsp/examples/equities/mkhdb.q" -db "$DB" -q
    fi
    QSP_ARGS=(-db "$DB" -policy "$QSP/di/qsp/examples/equities/policy" -export quant)
    LAYOUT="one process: qsp's own equities example, data and policy together, on $QSP_PORT" ;;
  largeequities)
    PEOPLE="llmu1 llmu2 llmu3 llmu4 desku1 qspaudit"
    # qsp's own -example -large: its large database and the surveillance policy; LARGEEQUITIES_DB
    # names the database if it is somewhere else
    if [[ -n "${LARGEEQUITIES_DB:-}" ]]; then
      [[ -d "$LARGEEQUITIES_DB" ]] || die "no database at LARGEEQUITIES_DB=$LARGEEQUITIES_DB"
      QSP_ARGS=(-db "$LARGEEQUITIES_DB" -policy "$QSP/di/qsp/examples/equities/policylargeequitiesdb")
    else
      [[ -d "$QSP/di/qsp/examples/equities/largeequitiesdb" ]] || die "no largeequitiesdb in $QSP/di/qsp/examples/equities: it is built outside this repository - set LARGEEQUITIES_DB to where it is"
      QSP_ARGS=(-example -large)
    fi
    # a second edge, for agents: it takes the user an agent acts for from a header, and answers only
    # this machine - the way an agent platform behind a trusted gateway would reach agenticq
    AGENT_PORT=$((EDGE_PORT + 100))
    LAYOUT="qsp on the large database on $QSP_PORT; two edges on one agenticq - people on $EDGE_PORT, agents on $AGENT_PORT (X-Agent-User)" ;;
  windfleet)
    PEOPLE="ops_lead northsea_eng researcher"
    DB="$DIR/db"
    [[ -d "$DB" ]] || { mkdir -p "$DIR" && chmod 700 "$DIR" && q "$QSP/di/qsp/examples/windfleet/mkhdb.q" "$DB" -q; }
    QSP_ARGS=(-db "$DB" -policy "$QSP/di/qsp/examples/windfleet/policy" -export ops_lead)
    LAYOUT="one process: qsp loads the database ($DB) and the policy folder, on $QSP_PORT" ;;
  gridops)
    PEOPLE="ctrl_eng crew_ash crew_brk crew_cal welfare1 planner1 reg1 greenline1 public105 dpo1 director"
    DB="$DIR/db"
    if [[ ! -d "$DB" ]]; then
      echo "building the gridops HDB in $DB (about two minutes, 7GB; GRIDOPS_SCALE=small for a quick one)"
      mkdir -p "$DIR" && chmod 700 "$DIR"
      q "$ROOT/examples/gridops/data/mkhdb.q" "$DB" -scale "${GRIDOPS_SCALE:-full}" -q
    fi
    # the data in a process of its own, as a gateway or HDB you already run would hold it: qsp holds
    # only the policy, sends each policed query there, and keeps results it has seen (-cache)
    DATA_PORT=$((QSP_PORT + 1))
    DATA_ARGS=(-db "$DB" -policy "$ROOT/examples/gridops/policy")
    QSP_ARGS=(-gw "localhost:$DATA_PORT" -policy "$ROOT/examples/gridops/policy" -cache "$DIR/cache")
    LAYOUT="two processes: the data on $DATA_PORT (no qsp in it), qsp in front with only the policy on $QSP_PORT" ;;
  ticker)
    # an estate: qsp is the compiler qsp's demo.sh runs, in front of the ticker's own processes; its
    # gateway login is the estate's own (ticker-users.txt), password demo
    PEOPLE="trader1 trader2 tca1 tca2 delayed1 llm1 comp1"
    ESTATE="$QSP/di/qsp/examples/ticker"
    LAYOUT="an estate: qsp's compiler on $QSP_PORT plans each query; the ticker's gateway (5023) runs the plans on its RDBs, HDB and reference process" ;;
  *) die "no example $NAME in this script: add its people and data to the case above" ;;
esac

# the logins: made once, the people with the password demo, the service logins with random ones
mkdir -p "$DIR" && chmod 700 "$DIR"
if [[ ! -f "$USERS" ]]; then
  mkdir -p "$(dirname "$USERS")"
  { for p in $PEOPLE; do echo "$p:demo"; done
    [[ -n "${ESTATE:-}" ]] || echo "$QSP_LOGIN:$(openssl rand -hex 12)"
    echo "$EDGE_LOGIN:$(openssl rand -hex 12)"; } > "$USERS"
  chmod 600 "$USERS"
fi
pass() { grep "^$1:" "$USERS" | head -1 | cut -d: -f2-; }
missing=""; for p in $PEOPLE; do grep -q "^$p:" "$USERS" || missing+=" $p"; done
[[ -z "$missing" ]] || echo "examples/run.sh: note: $USERS has no line for$missing - they can't sign in (add user:demo lines, or delete the file to have it made again)" >&2
EDGE_PASS="$(pass "$EDGE_LOGIN")"
[[ -n "$EDGE_PASS" ]] || die "$USERS has no line for the edge's login $EDGE_LOGIN: add $EDGE_LOGIN:PASSWORD (any), or delete the file to have it made again"
if [[ -n "${ESTATE:-}" ]]; then
  QSP_PASS=demo
else
  QSP_PASS="$(pass "$QSP_LOGIN")"
  [[ -n "$QSP_PASS" ]] || die "$USERS has no line for qsp's gateway login $QSP_LOGIN: add $QSP_LOGIN:PASSWORD (any), or delete the file to have it made again"
fi
export QSP_PASS EDGE_PASS

for p in "$CORE_PORT" "$EDGE_PORT" $AGENT_PORT; do up "$p" && die "port $p is taken: is this example already running? Stop it, or change the ports in $CFG"; done

PIDS=()          # what this script starts, stopped when it stops
STOPS=()         # ...and the estate's own stop commands, for what it started
trap '[[ ${#PIDS[@]} -eq 0 ]] || kill "${PIDS[@]}" 2>/dev/null || true; for c in "${STOPS[@]}"; do $c >/dev/null 2>&1 || true; done' EXIT
if [[ -n "${ESTATE:-}" ]]; then
  # the estate, in the order it needs: the tick stack (tickerplant, RDBs, HDB, reference, its own
  # gateway on 5013), then qsp's compiler (5020) and the gateway that runs its plans (5023). Each is
  # started only if it isn't up, in screen sessions (screen -ls), and stopped on the way out if it
  # was started here
  [[ -x "$ESTATE/demo.sh" && -x "$ESTATE/run.sh" ]] || die "no $ESTATE/demo.sh or run.sh: this qsp has no ticker estate"
  [[ -d "${TICKER:-$HOME/projects/ticker}/code" ]] || die "no kdb+tick stack at ${TICKER:-$HOME/projects/ticker}: set TICKER (see $ESTATE/README.md)"
  if ! up 5013; then
    echo "starting the tick stack (tickerplant, two RDBs, HDB, reference, gateway)"
    "$ESTATE/run.sh" >"$DIR/ticker.log" 2>&1 || { tail -5 "$DIR/ticker.log" >&2; die "the tick stack did not start: see $ESTATE/README.md"; }
    STOPS+=("$ESTATE/run.sh stop")
  fi
  if ! up "$QSP_PORT"; then
    (cd "$QSP" && "$ESTATE/demo.sh") >"$DIR/estate.log" 2>&1 || { tail -5 "$DIR/estate.log" >&2; die "the compiler did not start: see $ESTATE/README.md"; }
    STOPS=("$ESTATE/demo.sh stop" "${STOPS[@]}")
    for _ in $(seq 1 60); do up "$QSP_PORT" && up 5023 && break; sleep 0.5; done
  fi
  up 5023 || die "the compiler is up but its gateway (5023) is not: $ESTATE/demo.sh stop, then again"
else
  # qsp, serving the data, with agenticq's gateway login; it stops a query after 30 seconds (-T),
  # and -w caps the memory one may take, QSP_MEM MB
  up "$QSP_PORT" && die "port $QSP_PORT is taken: is this example's qsp already running? Stop it, or change [qsp] address in $CFG"
  if [[ ${#DATA_ARGS[@]} -gt 0 ]]; then
    # the data process: qsp-mod's stand-in for your own gateway - it loads the data and the q the
    # policy's row filters call (defs.q), and has no qsp in it
    up "$DATA_PORT" && die "port $DATA_PORT is taken: is this example's data process already running?"
    q "$QSP/di/qsp/examples/gateway/data.q" -p "$DATA_PORT" "${DATA_ARGS[@]}" -q </dev/null >"$DIR/data.log" 2>&1 &
    PIDS+=($!)
    for _ in $(seq 1 240); do up "$DATA_PORT" && break; sleep 0.5; done
    kill -0 "${PIDS[-1]}" 2>/dev/null || { cat "$DIR/data.log" >&2; die "the data process did not start"; }
  fi
  # a key qsp signs each receipt with, made once and kept with the example: the browser's receipt
  # inspector, and qsp's verify, can then show a result is the one qsp returned
  KEYS="$DIR/keys/receipts"
  if ! ls "$KEYS"/*.key >/dev/null 2>&1; then
    mkdir -p "$DIR/keys" && chmod 700 "$DIR/keys"
    (cd "$QSP" && printf 'qsp:use`di.qsp\nqsp.newreceiptkey "%s"\nexit 0\n' "$KEYS" | q -q >/dev/null 2>&1) || true
    ls "$KEYS"/*.key >/dev/null 2>&1 || die "could not make a receipt key in $KEYS"
  fi
  q "$QSP/di/qsp/bin/serve.q" -p "$QSP_PORT" -U "$USERS" -gateway "$QSP_LOGIN" "${QSP_ARGS[@]}" -config "receiptkeys=:$KEYS" -w "${QSP_MEM:-4000}" -q </dev/null >"$DIR/qsp.log" 2>&1 &
  PIDS+=($!)
  for _ in $(seq 1 120); do up "$QSP_PORT" && break; sleep 0.5; done
  kill -0 "${PIDS[-1]}" 2>/dev/null || { cat "$DIR/qsp.log" >&2; die "qsp did not start"; }
fi

# the docs site at /docs/, once it is built (python3 docs/site/build.py), unless the config names its own
EDGE_ARGS=(); DOCS="$ROOT/docs/site/dist"
if [[ -n "$CFG_DOCS" ]]; then DOCS_AT="http://localhost:${EDGE_PORT}/docs/"
elif [[ -f "$DOCS/index.html" ]]; then EDGE_ARGS=(--docs "$DOCS"); DOCS_AT="http://localhost:${EDGE_PORT}/docs/"
else DOCS_AT="not built: python3 docs/site/build.py, then start the example again"; fi

"$ROOT/.venv/bin/agenticq" doctor -c "$CFG" || echo "(doctor found something to fix: the chat may not answer until it is)"
if [[ -n "$AGENT_PORT" ]]; then
  # the agents' edge, once agenticq's q process is up: the same agenticq, the user from a header
  ( for _ in $(seq 1 120); do up "$CORE_PORT" && break; sleep 0.5; done
    exec "$ROOT/.venv/bin/agenticq" edge -c "$CFG" --port "$AGENT_PORT" --auth-header X-Agent-User ) >"$DIR/agents-edge.log" 2>&1 &
  PIDS+=($!)
fi
cat <<MSG

  agenticq's $NAME example
  layout   $LAYOUT
  open     http://localhost:${EDGE_PORT}/ and sign in as one of: $PEOPLE
  password demo
  ask      examples/$NAME/README.md has questions for each of them, and how it is put together
  docs     $DOCS_AT
  kept in  $DIR
MSG
[[ -z "$AGENT_PORT" ]] || echo "  agents   http://localhost:${AGENT_PORT}/api/agent with X-Agent-User - examples/$NAME/agents.sh compares models"
echo
"$ROOT/.venv/bin/agenticq" up -c "$CFG" "${EDGE_ARGS[@]}"
