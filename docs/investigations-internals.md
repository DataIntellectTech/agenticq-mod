# How the investigation room works

This is the technical reference for agenticq's investigation features: what each one computes, from
which data, under whose access, and where it falls short. [investigations.md](investigations.md) is
the user's guide. [investigations-lab.html](investigations-lab.html) tests whether the room is worth
keeping.

In one sentence: the room takes **one result table** that qsp already returned to the user, reruns
the query behind it as that user, and does **arithmetic on the rows** in Python. It compares two
groups, reweights and slices them, applies a hypothetical, or walks the rows in time order to see
when a rule would have fired. No model is involved, except in "counterevidence". Nothing reads more
data than the user's own query did.

Every figure below was produced by the code on the largeequities example, as llmu2.

## Where it lives

| Part | Code | What it does |
| --- | --- | --- |
| The maths | `src/agenticq/edge/analysis.py` | `recipe` validates a comparison definition. `evaluate` computes the comparison, the checks, a what-if and a replay. It is pure: rows in, numbers out |
| Findings and watches | `src/agenticq/edge/findings.py` | `POST /api/findings`: run, save, list, note, watch, counter, delete. The recheck loop |
| Fetching the rows | `di/agenticq/ipc/init.q`, the edge-only `evidence` op | Reruns the query as the user through the monitor path (`monrun`), and returns every row up to `monitorrows` |
| The room in the browser | `ui/findings.js`, `ui/findings.css` | The Challenge panel, the what-if and replay controls, Save, Bind, the Investigation tab |
| Binding and handoff | `ui/desk.js`, `src/agenticq/edge/desk.py` | A bound tile carries a recipe, and is recalculated when a board opens |
| Voice | `src/agenticq/voice/call.py`, tool `investigate` | The same actions by voice: list, open, challenge, scenario, replay, counter, pin, save, watch, note, close |
| Policy rehearsal | `src/agenticq/impact.py`, `di/agenticq/bin/impact.q` | Offline: runs everyone's saved work under two policies and reports what changes |

## The path of one challenge

1. The user presses **Challenge** on a chart or answer, or the voice calls `investigate`. The browser
   sends `POST /api/findings` with `action: run`, the session, the chart's **receipt id** and a
   **recipe**. The browser never sends the query or the rows.
2. The edge asks the core for that receipt (`receipt` op). It takes the **query text from qsp's
   receipt**, and refuses a receipt whose signature does not verify. Unsigned development receipts
   are allowed, and labelled as unsigned.
3. The edge sends the query to the core's `evidence` op, which runs it **as the signed-in user**
   through qsp, exactly like a monitor. The row filter, the column grants and the size limits all
   apply. Unlike the ordinary query API, which returns at most `rowcap` rows (100), `evidence`
   returns the full table up to `monitorrows` (10,000), and only to the edge. A new receipt comes
   back with it.
4. `analysis.evaluate(rows, recipe, scenario, cutoff)` runs in a worker thread and returns the
   observed comparison, the checks, the strata breakdown, an optional what-if, an optional replay,
   and counts of the rows included and omitted.
5. The browser draws it. Saving, watching and binding come later and are separate actions.

The receipt covers the source result. The comparisons and hypotheticals are computed by the edge
from that result, and are not signed.

## The recipe

A recipe is the whole definition of a comparison: column names and settings, with no data. It is
what gets saved in a finding, bound to a chart, and sent with a board.

| Field | Meaning | Rules |
| --- | --- | --- |
| `metric` | the numeric column compared | required |
| `group` | the column whose values are the two sides | needed if `left` or `right` is given |
| `left`, `right` | the two group values compared, such as `IS` and `TWAP` | default: the first two groups in sort order. With no `group`, `left` is compared with `threshold` |
| `method` | how each side's rows become one number: `mean`, `weighted`, `sum` or `latest` | default `mean`. `weighted` needs `weight` |
| `weight` | the weight column for `weighted` | every weight must be positive |
| `stratum` | a column to slice by, used for the like-for-like checks and for what-if exclusions | at most 100 values |
| `time` | the event-time column. Enables the earlier and later halves, `latest`, and replay | dates, timestamps or times of day |
| `known` | when each row became available, for replay | a row counts from the later of `time` and `known` |
| `threshold`, `direction` | the replay rule: the value is above or below `threshold` | |
| `streak` | how many readings in a row the rule needs | 1 to 1,000 |
| `gap` | seconds: a longer gap between readings resets the streak | 0 for no limit |
| `second`, `second_threshold` | an optional second column that must also be above its threshold | |
| `event`, `horizon` | a 0/1 outcome column, and how many hours ahead an alert may anticipate it | for hit and miss counts |

A table can have at most 250 groups. A row with a missing group or stratum label is an error. A row
whose metric is null or not a number is left out and counted in `omitted`.

## The observed comparison

Each side, `a` (left) and `b` (right), is the group's rows reduced by the method:

| Method | Value |
| --- | --- |
| `mean` | the plain mean of the metric over the group's rows. Each row counts once, whatever it summarises |
| `weighted` | Σ(metric × weight) / Σ weight |
| `sum` | Σ metric. Often meaningless for rates: the sum of two averages is not an average |
| `latest` | the metric at the group's latest `time`, if exactly one row has that time. Otherwise insufficient. A missing last reading never falls back to an older one |

The **state** is `above` (a > b), `below`, `equal` (within a relative 1e-12), or `insufficient`
when either side has no value.

**A "row" is a row of the result table, not of the database.** If the query already aggregated,
say to one row per algo and difficulty, then `mean` gives each of those rows equal weight. Weighting
by the order count `n` reproduces the per-order average.

## The checks behind Challenge

Each check recomputes `a` and `b` a different way. A check is marked **changed** when its state
differs from the observed state, and neither of them is insufficient. Changed checks are the
finding's **objections**.

| Check | How it's computed | When it runs |
| --- | --- | --- |
| Equal rows | the `mean` method | when the observed method isn't `mean` |
| Weighted mean | the `weighted` method | when a weight is set and it isn't the observed method |
| Totals | the `sum` method | when there are two sides and the observed method isn't `sum` |
| Earlier half, Later half | the observed method on rows before, then after, the **midpoint of the time range**: (earliest + latest) / 2, not the median row | when `time` is set |
| Trim each extreme | drops the single highest and lowest row of each side, then the observed method | when each side has at least 4 rows, and the method isn't `latest` |
| Without *s* | leaves out stratum *s* from both sides. One check per stratum | when `stratum` is set |
| Equal shared strata | the plain mean, over the strata where both sides have a value, of each stratum's figure | when `stratum` is set |

The strata breakdown, which is each stratum's `a` and `b` on its own, is returned beside the checks.

### Worked example: the algo ranking

On 7 October, as llmu2, slippage against arrival price by algo and difficulty: 10 rows (5 algos ×
easy and hard), each with `n` orders and the average `slip` in bps. A hard order is one whose spread
at arrival was wider than 6 bps. The recipe: `metric slip`, `group algo`, `left IS`, `right TWAP`,
`method weighted`, `weight n`, `stratum difficulty`.

| | IS | TWAP | State | Changed |
| --- | ---: | ---: | --- | --- |
| **Observed**, weighted by orders | 2.9078 | 2.4448 | above (IS worse) | |
| Equal rows: easy and hard count the same | 2.5828 | 2.7580 | below | yes |
| Totals: easy plus hard | 5.1656 | 5.5159 | below | yes |
| Without easy: hard orders only | 3.3886 | 3.3996 | below | yes |
| Without hard: easy orders only | 1.7770 | 2.1163 | below | yes |
| Equal shared strata | 2.5828 | 2.7580 | below | yes |

Every check reverses the ranking, because IS was given 11,297 hard orders and 4,803 easy ones,
against 3,043 and 8,843 for TWAP. Per order, IS is worst only because of its mix. Within each
difficulty it is better. Trim doesn't run (each side has two rows), and there is no time column, so
there are no halves.

The same challenge on account A7 against A4 (half-hourly one-minute markout, `method mean`,
`time hour`) changes nothing. Observed +0.587 against −1.050 bps. Earlier half +0.321 against −1.075,
later half +0.897 against −1.020, trimmed +0.583 against −1.030. This is the finding that holds.

### What the checks are, and are not

- They show whether a conclusion **depends on a choice**: weighting, period, extremes, one stratum.
  They are not significance tests. There are no confidence intervals, p-values or minimum sample
  sizes. A check on two rows counts as much as one on two thousand.
- They only find confounders **already in the result**. The algo reversal shows because the query
  had a difficulty column. The room did not discover difficulty: someone had to put it in the query
  and choose it as the stratum. Without it, Challenge sees only the weighting checks.
- **Equal shared strata** gives every stratum the same say, so a stratum of one order counts as
  much as one of 11,000. The policy's `fair_execution_comparison` term warns against exactly this,
  and asks for every group to be weighted by the same combined counts. In the example the two agree
  only because there are two well-filled strata.
- **Trim** drops exactly one row from each end, whatever the group's size.
- **Halves** split the time range at its midpoint, so with uneven activity one half can hold most of
  the rows.
- **Totals** of a rate are usually meaningless, and are offered for counts and amounts.

## What-if

A scenario is arithmetic on the same rows, held beside the observed comparison and never mixed into
it:

- `change`: multiply the **left** group's metric by (1 + change/100), between −100% and +1,000%.
  The right side is unchanged.
- `exclude`: drop one stratum from **both** sides.

It is computed with the observed method. IS −20% gives 2.3262 against TWAP's 2.4448; excluding hard
orders gives 1.7770 against 2.1163. A finding can't be saved, bound or sent for counterevidence while
a scenario or a replay cutoff is active, so a hypothetical never becomes the stored result.

## Replay and backtest

Replay answers: had this rule been running, when would it have fired? It is computed on the current
result, under today's access.

1. Each row becomes a reading at `at` = the later of its `time` and its `known` time.
2. A replay **cutoff** drops readings with `at` after it. The observed comparison and checks then use
   only what was known by the cutoff. The slider offers up to 120 evenly spaced cutoffs from the
   distinct `at` values.
3. For each group separately, the readings are walked in `at` order with a counter. A reading that
   meets the rule (`metric` above or below `threshold`, and `second` above `second_threshold` if
   set) adds one. Any other reading resets it to 0, and so does a gap longer than `gap` seconds.
   **The rule fires when the counter reaches `streak` exactly**, so once per unbroken run. After a
   reset it can fire again.
4. With an `event` column, alerts are matched to outcomes one to one, in time order. An alert
   anticipates an event if it comes before it, by no more than `horizon` hours. The result gives
   hits, misses (events no alert anticipated), unmatched alerts and the mean lead time in minutes.

On A7's markout, with the rule "above 0 bps for 3 half-hours in a row":

| Variant | Alerts |
| --- | --- |
| as recorded | A7 at 10:30 (after +1.03, +0.28, +0.15), and again at 13:00 after a negative 11:30 bucket reset the count |
| each figure available an hour after its bucket (`known` = bucket + 1 h) | A7 at 11:30 and 14:00 |
| threshold 0.5 bps | A7 at 14:30 only |
| cutoff 10:00 | none yet |

Replay can't see what the data looked like back then. Later corrections and whole-period figures
leak into it. It doesn't restore an older database or an older policy. One row per reading, in one
time zone, is the shape it expects.

## Findings

**Save** writes a private finding as JSON to `<desk>/<sha256 of the login>/findings/<24 hex>.json`.
The desk folder is `AGENTICQ_DESK_DIR`, or `~/.agenticq/boards` by default. A finding holds:

- the owner, a title, and a `measure`: the business term, used to spot competing definitions;
- the **query text**, taken from qsp's receipt, and the recipe;
- the first receipt id, and the latest one;
- the state and objections, plus a history of up to 40 entries, each with the time, state, receipt
  and objections;
- up to 60 notes, each an assumption, hypothesis, evidence, question or decision;
- up to 12 counterevidence reviews (receipt ids and the session, not the text);
- the watch interval, when it runs next, and whether it is paused.

It stores **no result rows**. Reopening a finding reruns the query. Each user can keep 80 findings.

**Recording.** A history entry is added on the first run, and on any rerun where the state or the
set of objections changed. A change also sets `change` (previous state, new state, new and resolved
objections) and `changed`, which flags the finding on the Desk until the user acknowledges it.
Reruns with a scenario, a cutoff or an edited recipe are never recorded. An edited recipe can be
saved as a new finding.

## Watches

A watch reruns a saved finding every 5 to 1,440 minutes, as its owner, without a model. Each user
can run 12 watches.

- One loop runs inside the edge, so run **one edge per Desk folder**. Every 20 seconds it scans
  every finding file and runs those that are due.
- A due finding goes the whole way again: the query from the finding, `evidence` as the owner, then
  `evaluate`. The result is recorded as above.
- A failure pauses the watch: a refusal, the source being unavailable, the column disappearing, or
  a timeout. It stays paused until the user resumes it.
- The browser polls every 30 seconds or so, and the Desk shows changed findings. During a call, the
  voice can be told. Nothing is sent by email or anywhere else.
- The finding is read again after each run before anything is written, so a stop, a delete or a
  note made during the run is not overwritten.

A watch only fires when the data changes. On a historical database, like largeequities, it never
will.

## Counterevidence

`action: counter` reruns the comparison, then starts a separate analyst turn, with the configured
model, as the user. It has a fixed instruction: try to disprove the comparison with an alternative
population, period, weighting or benchmark; check coverage and sample sizes; cite receipts; say if
it is inconclusive; save or export nothing. The analyst gets the query, the recipe and the observed
comparison as workspace context. It has 3 minutes, and an answer citing no fresh receipts is
rejected. On a saved finding, the review's receipt ids and session are kept, but not its text. The
text stays in that chat.

## Binding a comparison to a chart, and handing it on

**Bind** (by voice, `pin`) stores the recipe in the tile's spec as `finding`, and sets a caption
such as `IS > TWAP · 2.9078 vs 2.4448`. Saving the board saves the recipe with it, not the numbers.

When anyone opens the board, its own or one handed on, each tile's query reruns as **the reader**.
For a bound tile, the browser then calls the room with the new receipt and the stored recipe, and
replaces the chart, the recipe and the caption with the recalculated ones. On a board handed on,
the title becomes `<metric> / Your scope`. So llmu4, who sees MSFT only, gets
`IS > TWAP · 3.0033 vs 2.2402` from 1,122 orders, and llmu2's figures never reach them. If any
query is refused, the board stops loading and shows the reason. That is what happens when llmu3
opens a chart that needs the account column.

What a handed-on board carries (`desk.py`): every tile's query and chart settings, the board's name
and the sender's note. A **bound** tile also carries its recipe, but loses its title, caption,
layers, highlights, stored result and question, and the sender's row count is not sent: the
calculation travels, never the sender's verdict or counts. An unbound tile keeps its question, and
the sender's row count, so the reader can be told when theirs differs. Names, notes, queries and the
comparison's group labels travel **as written**, so a figure typed into a note does travel.

## Rehearsing a policy change

`python -m agenticq.impact --before OLD --after NEW --desk DESK [--store STORE] [--db HDB] [--measure] --out DIR`
runs offline, on copies, as the data steward.

1. **Inventory.** From the Desk copy: saved boards, pending handoffs, findings, watches and recent
   briefing query lists. From the store copy: monitors, and the last successful query of each
   answered turn in `agenticq.log`. Desk folders are matched to logins by the hash of the login.
2. **Explain**, always. For each saved query, under each policy in its own q process: is it
   allowed, how does qsp rewrite it, and its query template.
3. **Measure**, with `--measure`. Each query also runs under both policies, and a digest of each
   result is compared. Findings of up to 10,000 rows are recomputed with `evaluate`, so a
   conclusion that flips shows as `before` and `after` states.
4. **Status**, the first that applies: `blocked` or `newly allowed` (whether it may run changed),
   `already refused`, `execution failed`, `result changed` (the digests differ), `rewrite changed`,
   `review policy dependencies` (`defs.q`, `terms.csv`, `config.csv` or `functions.csv` differ between the two policies), `no difference detected`.
5. **Competing definitions.** Findings and answers are grouped by their business term. The term is
   lowercased, and any number becomes `#`, so "Algo slippage 42" and "algo slippage 17" match. If
   one term has more than one query template or recipe (metric, method, weight, stratum), it is
   reported, with draft rows for `terms.proposed.csv`.

`impact.json` holds the counts, each workload's status, and the disagreements. `tests.proposed.csv`
only checks that the saved queries still run. No policy is edited. A clean result on one snapshot
doesn't prove the policy is right in general: ordering, clock-dependent expressions and data that
arrives later can all change results.

## Limits

| Limit | Value |
| --- | --- |
| Rows read per comparison | `monitorrows`, 10,000 by default |
| Groups and strata | 250 and 100 |
| Findings and watches per user | 80 and 12 |
| Watch interval | 5 to 1,440 minutes |
| History, notes and reviews per finding | 40, 60 and 12 |
| Recheck scan | every 20 s, in one edge |
| Counterevidence timeout | 180 s |
| Replay cutoffs on the slider | 120 |
| Request body | 32 KB |
