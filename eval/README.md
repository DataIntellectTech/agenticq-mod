# The 42-question eval, like for like with the surveillance agent

The surveillance agent's 22 held-out questions and 20 conversation turns, asked of agenticq's
agent - the same server-side loop the browser chat uses - and scored with the surveillance eval's
own code against the truths its runs were scored on. Results are in
[docs/demo/comparison.md](../docs/demo/comparison.md).

`agenticq eval` asks the questions and writes one record per question (or conversation). The
scorers live with the question set in qsp-mod, `di/qsp/examples/agents/eval/agenticq/`:

| file (qsp-mod) | does |
|---|---|
| `score_like_surveillance.py` | scores the single questions with surveillance's `score` and `replay_verdict`; `replay.q` re-runs each query through qsp as its user |
| `grade_convo.py` | grades the conversation turns with surveillance's check functions and its YES/NO judge prompt |
| `totals.py` | correctness, model calls, time, tokens and cost |

```sh
SURV=~/projects/surveillance_ai_agent; EVAL=~/projects/qsp-mod/di/qsp/examples/agents/eval; R=$EVAL/runs/NAME
# qsp on the large database, agenticq pointed at it, and an edge that takes the user from a header.
# In agenticq.toml: [auth] header = "X-Eval-User", [models] rpm = 1000, timeout = 300,
# [agent] guidance = "agents/guidance/equities.md"
q ../qsp-mod/di/qsp/bin/serve.q -p 5100 -U USERS -large -gateway agenticq -w 8000 &
.venv/bin/agenticq up &
.venv/bin/agenticq eval --mode single --input $EVAL/questions-surveillance.json --outdir $R/single --model gpt-5.5
.venv/bin/agenticq eval --mode convo --input $EVAL/conversations-surveillance.json --outdir $R/convo --model gpt-5.5
$SURV/.venv/bin/python -B $EVAL/agenticq/score_like_surveillance.py --surveillance $SURV \
    --qsp ~/projects/qsp-mod/di/qsp --truth ~/projects/qsp/semantic/eval/resolved --rundir $R/single
(cd $SURV && .venv/bin/python -B $EVAL/agenticq/grade_convo.py --surveillance $SURV --rundir $R/convo)
python3 -I $EVAL/agenticq/totals.py $R
```

`--budget DOLLARS` stops asking once the answers so far cost more; `--skip-existing` resumes a run.
A run costs about $2-6 and takes 10-30 minutes. `-B` keeps the surveillance repository unchanged.
The agent's reasoning effort is `[agent] reasoning` (low by default); OpenAI's models go through
the Responses API, which lets them reason while they call tools. Each record's `query` is the
query behind the answer (the one its figures trace to), and its calls keep each result's facts
(status, rows, receipt) within the record's limit. Results so far: `docs/demo/comparison.md`, and
`results.md` beside the question set in qsp-mod.
