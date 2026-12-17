# A wind fleet: qsp's windfleet example

Ten days (2026.10.01 to 2026.10.10) of a fleet of 30 turbines at six wind farms - offshore in the
North Sea, onshore in Scotland and Texas: five-minute telemetry, faults and maintenance, with
turbines and sites as reference data. Nothing financial: agenticq and qsp know nothing of the domain
but what the policy describes.

```bash
examples/run.sh windfleet         # then open http://localhost:8081/, password demo
```

## How it's put together

Your data and your policy, in place of qsp's: the way to start with a database you already have.

```
 browser ── agenticq edge :8081 ── core :8091 ──(as the person)──▶ qsp :5110
                                                                   serve.q -db DB -policy DIR
```

- **The data** is an ordinary kdb+ HDB, built once into `~/.agenticq/examples/windfleet/db` by
  qsp-mod's `examples/windfleet/mkhdb.q`.
- **The policy** is a folder of CSVs in qsp-mod's `examples/windfleet/policy`: `tables.csv` (what
  each table is, its time column), `grants.csv` and `members.csv` (who reads which rows and columns),
  `terms.csv` (the fleet's terms: availability, capacity factor). `q di/qsp/bin/policy.q -dir
  policy` checks it, and a pull request to it is reviewable like code.
- **The agent learns the domain from the policy alone**, plus a page of guidance
  ([agents/guidance/windfleet.md](../../agents/guidance/windfleet.md)). Nothing in agenticq or qsp
  knows about turbines: compare this README's questions with equities' and nothing else changed.


## Who sees what

| sign in as | sees |
|---|---|
| `ops_lead` | the whole fleet, including repair costs, technicians and warranty contracts |
| `northsea_eng` | the two North Sea farms only (`DOGGER`, `HORNSEA`), without costs, technicians or warranties |
| `researcher` | the whole fleet, without costs, technicians or warranties |

## Two stories in the data

**A gearbox failing.** Over 2026.10.07 and 08, turbine T07 at HORNSEA runs hotter and shakes harder -
gearbox temperature 67 → 83 → 100 °C, vibration 3.5 → 6.4 → 11.1 mm/s - and its output sags below its
power curve, until a gearbox fault at 14:20 on the 8th: four hours down, $48,500 to repair.

**A Simpson's paradox.** Vestas has the most faults in total, because most Vestas turbines sit in the
North Sea's gales. Within calm and within gale conditions alike, Vestas is the most reliable.

## Things to ask

**As `ops_lead`**
- *Which turbine should we have caught before it failed this week, and what were the warning
  signs?* The agent finds T07's fault, then its telemetry in the days before.
- *What did faults cost us by site, and which manufacturer was the most expensive to repair?*
- *Rank the manufacturers by reliability.* A good answer compares like with like (the
  `fair_reliability_comparison` term) and shows the raw count beside it: the paradox.
- *What was each site's capacity factor over the ten days, against its target?*

**As `northsea_eng`**
- *How did our turbines perform last week?* Only DOGGER and HORNSEA: qsp filters the rows, and the
  receipt names the filter.
- *What did the T07 repair cost?* Refused: costs are hidden from this role. The agent says what it
  can't see, and answers the rest - the downtime, the fault, the telemetry before it.
- *Compare HORNSEA with the Texas farms.* The Texas farms aren't there to compare: the brief this
  role's agent is given shows only DOGGER and HORNSEA, so it says what it can't see.

**As `researcher`**
- *Is there a relationship between wind speed and gearbox temperature across the fleet?*
- *Which technicians fixed the most faults?* Refused: technicians are hidden.

## What to look for

The same as the equities example: the trace of each step, receipts, the check of every number, and
the report's charts drawn from receipted results. Here, also, the guidance file the agent carries
for this data: `agents/guidance/windfleet.md`.
