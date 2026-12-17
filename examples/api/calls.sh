#!/usr/bin/env bash
# agenticq's tools from the shell, as a program brings its own logic: a session, what the user may
# read, a query with its receipt, a refusal with its fixes, and a check of an answer's numbers.
#   AGENTICQ_PASSWORD=demo examples/api/calls.sh quant1        (with examples/run.sh equities running)
# Needs curl and jq.
set -euo pipefail
U="${1:-quant1}"; URL="${AGENTICQ_URL:-http://localhost:8080}"
call() { curl -sf -u "$U:${AGENTICQ_PASSWORD:-demo}" -H 'Content-Type: application/json' -d "$2" "$URL/api/$1"; }

S=$(call open '{"client":"calls.sh"}' | jq -r .data)
echo "session $S"

echo; echo "== what $U may read (brief): each table and its columns"
call brief "{\"session\":\"$S\"}" | jq -r '.data.tabs[] | "\(.tbl): \(.columns | join(", "))"'

echo; echo "== a query: the result, what qsp ran, and its receipt"
Q='select vwap:size wavg price by sym from trades where date=2026.10.08'
R=$(call query "{\"session\":\"$S\",\"query\":\"$Q\"}")
echo "$R" | jq '{status: .data.status, rows: .data.rows, ran: .data.rewritten, receipt: .data.receipt.id, first: .data.result[0]}'
RID=$(echo "$R" | jq -r .data.receipt.id)

echo; echo "== a refused query, with the fix qsp has already allowed"
call query "{\"session\":\"$S\",\"query\":\"select n:count sym from select sym, s:size from trades where date=2026.10.08 where s>100\"}" \
  | jq '{status: .data.status, code: .data.code, reason: .data.reason, fix: .data.fixes[0].query}'

echo; echo "== check an answer's numbers against the receipt"
V=$(echo "$R" | jq -r '.data.result[] | select(.sym=="NVDA") | .vwap')
call check "{\"session\":\"$S\",\"answer\":\"NVDA's VWAP was $(printf '%.2f' "$V"), and AAPL's was 999.\",\"receipts\":[\"$RID\"]}" \
  | jq '{summary: .data.summary, numbers: [.data.numbers[] | {text, verdict}]}'
