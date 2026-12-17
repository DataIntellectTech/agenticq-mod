# Investigations in AgenticQ and QSP

This is the user's guide. [investigations-internals.md](investigations-internals.md) explains how each feature works: the exact calculations behind Challenge, what-if and replay, how findings, watches and handoffs are stored and recalculated, and their limits.

**Start with Challenge on a chart or an answer that has a query receipt.** Check the measure and comparison, then try a different weighting, a historical cutoff or a hypothetical. Use **Save finding** to keep working in **Desk / Investigations**. Use **Bind to V1** (or the selected view) to make a comparison travel with a board. These are separate choices.

![The investigation room shows a ranking reversal on QSP's Windfleet example](investigation-room.png)

## A finding that changes your mind

In the synthetic Windfleet example, which manufacturer recorded more faults per turbine over October 1-10, 2026? The answer depends on the population and the weighting.

| Comparison tested in the browser | Vestas | Siemens | Higher rate |
| --- | ---: | ---: | --- |
| Operations lead, all permitted turbines | 3.3636 | 2.6000 | Vestas |
| Same login, equal weight for each site with both manufacturers | 1.6250 | 3.3750 | Siemens |
| Same board opened by the North Sea engineer, weighted by permitted turbines | 4.3750 | 7.0000 | Siemens |

The first two calculations use the same underlying result. The third uses a different access policy. Both effects can reverse a ranking. Before drawing a reliability conclusion, check exposure to adverse wind, time in service and coverage.

To reproduce this, run the following as `ops_lead` on the Windfleet example. Count the installed fleet first so sites with zero faults are represented.

```q
update perTurbine:(0^nf)%n from (select n:count turbine by site,manufacturer from turbines) lj select nf:count faultCode,downmins:sum downtimeMin by site,manufacturer from (select site,turbine,faultCode,downtimeMin from faults where date within 2026.10.01 2026.10.10) lj select manufacturer:first manufacturer by turbine from turbines
```

Choose `perTurbine`, `weighted`, weight `n`, group `manufacturer` and match within `site`. Recalculate to populate the group selector, then choose Vestas and Siemens. The screenshot comes from an isolated run without a model or signing key.

## Eight capabilities

1. **Challenge a conclusion.** Inspect equal-row and weighted means, totals, earlier and later periods, trimmed extremes, exclusions and common strata where applicable. The room highlights changes in direction or ties. Totals of rates can be meaningless, so check units. These checks show sensitivity. They do not establish statistical significance or causation. **Ask for counterevidence** starts a separate, read-only analyst turn with the configured model. It has a three-minute timeout and needs a fresh query receipt to return a review.
2. **Watch a conclusion.** Save it, open **Investigation** and choose an interval from 5 to 1,440 minutes. The edge reruns the saved query as its owner without a model. A direction change, loss of comparable observations or a new or resolved challenge creates a history entry. The Desk flags changes, offers a review acknowledgement and can cue an active call. Failed rechecks pause the watch. Stop or delete it even if the source has become unavailable.
3. **Replay and backtest.** Choose an event-time column, optionally select when each row became available, move the cutoff and run the rule. It supports above or below, consecutive readings, a maximum gap and an optional second threshold. An outcome flag enables hits, misses, unmatched triggers and mean lead time.
4. **Share a recalculating board.** Bind a comparison to a tile or add a comparison table. Save or hand off the board as usual. The receiver runs the query and comparison under their own QSP permissions. A bound tile carries the calculation and group labels. The generated caption, sender's row count, question and annotations are removed on handoff. An absent comparison group gives insufficient evidence. A refused query stops the load. Plain notes, board names, queries, settings and comparison labels can contain sensitive information and are shared as written. Review them before sending.
5. **Run a what-if.** Change the first measure by a percentage or exclude one stratum from both groups. Observed and hypothetical values share a scale. The calculation holds everything else fixed. Return to current observations to bind or save.
6. **Find disputed definitions.** Use the same business term when saving related findings. The steward tool groups competing query templates or aggregation choices under the same normalized measure, and checks repeated answered questions separately. Review the examples, owners and usage counts before selecting a definition.
7. **Rehearse policy changes.** Compare access decisions, rewrites and, optionally, actual staging results and finding directions for the saved workloads described below.
8. **Resume an investigation.** Keep private assumptions, hypotheses, evidence, questions and decisions with a saved comparison. Save before requesting an independent review to keep its receipt links and a link to the review text for as long as the source chat exists. Edits to a comparison can be saved as a new finding. Existing watches retain their original definitions.

During a call, try "Challenge this view using site as the matching column", "What happens if the first rate falls ten percent?", "Show the observed comparison again", or "Save this as fleet reliability and watch it every fifteen minutes." The voice tool can also open an investigation, record a decision or bind the current observation. A bound chart is refreshed on load. Use a separate live chart for streaming updates.


## Steward workflow

Run from the AgenticQ checkout with KDB-X on PATH, the sibling QSP module available, and **trusted staging copies** of each policy, the HDB, the Desk directory and optionally the agenticq store. Each policy's `defs.q` executes as code in a separate q process. Keep the report and copies private. Use an output directory that does not exist yet.

```bash
.venv/bin/python -m agenticq.impact \
  --before /staging/current-policy --after /staging/proposed-policy \
  --desk /staging/boards --store /staging/store \
  --db /staging/hdb --measure --out /staging/review-01
```

- Omit `--measure` for an explanation-only pass. Use `--db` for policies requiring loaded tables. With `--measure`, the tool also runs the workload on both policies, compares serialized result digests and recalculates comparisons for eligible tables of up to 10,000 rows. Ordering, clock-dependent expressions or nondeterministic queries can affect the comparison. A refusal or missing result needs investigation. Unchanged results on one snapshot cannot certify future access.
- The Desk inventory includes saved boards, pending handoffs, findings, watches and the most recent query lists captured for active scheduled briefings. Older boards may require matching the hashed folder to a login in either membership file. New schedules produce a manifest after a successful run. A schedule can generate different queries on its next run.
- `--store` adds the monitor checkpoint and the last successful query per answered turn in a complete copied `agenticq.log`. Use a consistent snapshot. Untouched historical questions and arbitrary paraphrases are outside the comparison.
- `impact.json` contains per-workload status, direction changes where measurable and candidate definition conflicts. `terms.proposed.csv` and `tests.proposed.csv` are drafts. The generated `runs` tests check whether source queries execute. A steward should verify the intended calculation, add expected-value and scope tests, and use the regular QSP policy review process. No production policy or term is edited. The review files can contain questions, login names and query text. Treat CSV cells as untrusted text.

## Runtime and evidence boundaries

Deploy the updated q service, Python edge and browser assets together. Restart the core and edge, then reload the browser. No QSP policy change is required. Configure a model for independent reviews and realtime voice for calls. Deterministic analysis and watch rechecks run without a model.

- The authenticated `POST /api/findings` surface accepts a session and receipt or an owner-scoped finding ID. It obtains the source query from QSP and reruns it with the signed-in identity through the edge-only evidence operation. It rejects a signed source receipt if verification fails. Unsigned development receipts are labelled. A receipt covers the source result. Comparisons and hypothetical values are derived by the edge.
- The analysis reads the full successful table up to the configured `monitorrows` limit, normally 10,000. A mounted chart uses the regular display cap. Aggregate high-cardinality inputs to at most 250 groups and 100 matching labels. Missing numeric values are counted separately. Weights must be positive. Latest comparisons need one reading at the latest event time per group.
- Replay is a cutoff on the current query result under today's access rules. Use one row per reading, one time zone and an availability column for late arrivals. A row becomes visible at the later of event and availability time. Subsequent corrections or whole-period aggregates can contain information unavailable at the historical cutoff. Replay does not restore previous database or policy versions. The slider samples up to 120 cutoffs. Rules fire once per consecutive run per group, in availability order. Matching pairs a trigger with one later outcome in the lead window. Unmatched triggers near the cutoff may still be pending.
- A single Desk edge owns the recheck loop. The loop scans every 20 seconds while the edge runs. The visible browser polls about every 30 seconds. No email or external notifications are sent. The Desk uses `AGENTICQ_DESK_DIR` or `~/.agenticq/boards`. Protect it as sensitive storage. It retains queries, labels, state, notes, receipt references and schedules' query lists. Findings do not persist result tables. Limits per user are 80 findings and 12 enabled watches. A finding keeps the latest 40 history entries, 60 notes and 12 independent review references. Deleting it stops the watch. Existing chats, QSP receipts and separately saved boards follow their own retention rules.

