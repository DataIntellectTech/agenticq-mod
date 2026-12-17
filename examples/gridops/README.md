# An electricity network: gridops

Marchland Power Networks, a fictional distribution network operator (DNO) in Great Britain, over
the autumn of 2026 (2026.09.01 to 2026.11.30). It has five depots, from 33/11kV primary substations
down to each of 78,000 customers, and Storm Corin crosses the region on 14 November. Nothing
financial: a network, the people it supplies, and the people who keep it running, each of whom may
see a different slice.

```bash
examples/run.sh gridops        # then open http://localhost:8083/, password demo
```

The first run builds the HDB in `~/.agenticq/examples/gridops/db`: about 7 GB, in about two minutes
(`GRIDOPS_SCALE=small` builds a week of three depots in seconds). `data/mkhdb.q` makes it; the same
seed gives the same data.

## How it's put together

Your data stays where it is. A plain kdb process holds it - standing in for an HDB or gateway you
already run - and qsp sits in front of it holding only the policy. qsp sends each query there
already rewritten as the person, so the data process needs no qsp, no logins and no changes.

```
 browser ── agenticq edge :8083 ── core :8093 ──(as the person)──▶ qsp :5120 ──(policed q)──▶ data :5121
 (chat, voice)                                                     policy, cache                 the 7GB HDB
                                                                   serve.q -gw localhost:5121    gateway/data.q
```

- **The data process** is qsp-mod's `examples/gateway/data.q`: it loads the HDB and the policy's
  `defs.q` (the q its row filters call, such as which depot a crew is in). Its log is
  `~/.agenticq/examples/gridops/data.log`.
- **qsp** (`serve.q -gw HOST:PORT -policy DIR`) has no data. It reads the tables' shapes from the
  policy's `schema.csv`, so it can check and plan a query without them, and it keeps results it has
  seen in `~/.agenticq/examples/gridops/cache` (`-cache`): ask the same thing twice and the second
  answer doesn't touch the data process.
- **The policy lives with this example** ([policy/](policy/)), not in qsp-mod, and `tests.csv` runs
  each grant against the data: `q ../qsp-mod/di/qsp/bin/policy.q -dir examples/gridops/policy -init
  ~/.agenticq/examples/gridops/db -test`.
- **Voice.** With `OPENAI_API_KEY` set, the chat has a mic and a call button: see [By voice](#by-voice).


## The data

| | tables | rows |
|---|---|---|
| the network | `depots` `primaries` `hvfeeders` `secondaries` | 5 depots, 20 primaries, 120 HV feeders, 1,663 secondaries |
| who is on it | `customers` `psr` | 78,600 supply points (MPANs); 13,600 on the Priority Services Register |
| measurements | `smartmeter` (half-hourly, per meter) `lvmonitor` (per secondary) `scada` (per feeder, per minute) `primaryload` `weather` (10 minutes) | about 2.4M smart meter readings a day |
| what went wrong | `events` (trips, reclosures, lockouts, alarms) `incidents` `restorations` `interruptions` (per customer) `etrs` `incidentareas` | |
| the response | `welfare` (calls, texts, door knocks) `generators` `calls` (the 105 power cut line) `crews` `workorders` | |

The rules and measures are real ones, simplified:

- Ofgem's interruption measures: CI (customers interrupted per 100 served) and CML (customer
  minutes lost per customer), and short interruptions under three minutes.
- The 12-hour guaranteed standard.
- The Priority Services Register, with medically dependent customers, and verification every two
  years.
- The statutory LV range (216.2–253 V), and N-1 firm capacity.
- No work at height when gusts exceed 50 mph.
- Smart meter data used only where five or more meters report (`lvmonitor`).

There are 23 business terms in `policy/terms.csv`, such as `customer_minutes_lost`,
`medically_dependent_off`, `firm_capacity_loading` and `etr_accuracy`.

## Who sees what

| sign in as | role | sees |
|---|---|---|
| `ctrl_eng` | control room | every feeder, alarm and incident; who is medically dependent, but not who they are or how to reach them; no costs |
| `crew_ash` `crew_brk` `crew_cal` | field crews | their own depot only: its network, incidents and properties with addresses, who is medically dependent (not why), and the door knocks they were sent on |
| `welfare1` | welfare team | the whole register: names, phones, needs, carers, doorstep passwords; no network machinery |
| `planner1` | network planning | every measurement, and `lvmonitor`'s privacy-safe smart meter view; no MPANs, addresses or register |
| `reg1` | regulatory reporting | interruptions per supply point, and the register's needs; no names or contact details |
| `greenline1` | a tree-cutting contractor | its own company's work orders, and the network only where it holds contracts |
| `public105` | the 105 power cut line | outages by postcode sector, 15 minutes behind; no feeders, substations or customers (the network's layout is critical national infrastructure) |
| `dpo1` | data protection | raw smart meter readings and personal data, one household at a time |
| `director` | operations director | control, planning and regulatory together: still no names, and no raw smart meter data |

`policy/tests.csv` pins all of this down as 59 tests:

```bash
cd ../qsp-mod && QPATH=$PWD q di/qsp/bin/policy.q -dir ../agenticq-mod/examples/gridops/policy -init ~/.agenticq/examples/gridops/db -test
```

## The stories in the data

**Storm Corin, 14 November.** Gusts to 79 mph at Ashmere and 70 at Brackenford. About 9,000
customers are interrupted, and the longest outage lasts 28 hours. Crews wait for the wind to drop
below 50 mph before they climb. The 105 line takes 632 calls in the day, with a median wait of
about nine minutes, and more than half of callers hang up. The first estimated restoration times are optimistic.

**Doreen Prothero.** She is on the register with an oxygen concentrator, on feeder 3 from
Brackenford primary 2 (`BRK_P2_F03`), and the storm takes her supply off at 08:41. Her register
entry was last verified in 2016, and the phone number on it no longer works. Three welfare calls
fail; a crew knocks on her door 9 hours 40 minutes after she went off, and a generator follows.
A welfare officer, or the regulator, can find her. A crew sees an address with a medically
dependent customer, and nothing more.

**The tree on BRK_P2_F03.** The feeder trips again and again through the autumn, and recloses each
time. Greenline's vegetation work order for it was due on 15 October and was finished on 18
November, four days after the storm locked the feeder out.

**Calder Meadows (CAL_P1).** A new estate full of heat pumps and EV chargers. In the cold snap of
24–27 November its primary runs above its 18 MVA firm capacity on four evenings, peaking at 21.2 MVA.
This is a security-of-supply breach, not an overload, and it is the planning case for reinforcement.

**Fenside Rise (EAS_P1_F02_S004).** Rooftop solar pushes the LV voltage above 253 V on sunny
September afternoons, and the secondary exports power back up the feeder.

## Things to ask

**As `ctrl_eng`**
- *Did any primary go over its firm capacity in the cold snap, and by how much?*
- *Which feeders tripped most this autumn, and how many of those trips reclosed?*
- *How many customers were off at 2pm on the day of the storm, by depot?* (`customers_off_at`)

**As `crew_brk`**
- *I'm on feeder 3 out of Brackenford primary 2. Which addresses on it have medically dependent
  customers, nearest the primary first?*
- *How many customers were off in Ashmere at noon on the storm day?* Refused: another depot. The
  agent says what it can't see.

**As `welfare1`**
- *During Storm Corin, which medically dependent customers did we fail to reach by phone, and how
  long until someone got to them?*
- *How many register entries are overdue for verification, by depot?*

**As `reg1`**
- *What were CI per 100 and CML per customer by depot this autumn, with and without the storm day?*
- *How accurate were our first estimated restoration times in the storm?*

**As `planner1`**
- *Which secondaries went over the statutory voltage limit in September, and do they have a lot of
  solar?*
- *Which customers are on BRK_P2_F03?* Refused: no MPANs or addresses for this role.

**As `public105`**
- *There was a power cut in XB2 4 on the 14th of November. How many homes were off and when did the
  last ones come back?*

**As `greenline1`**
- *Which of our vegetation jobs finished late this autumn, and did any of those feeders trip in the
  storm?* The agent can answer the first half. The trips are not this contractor's to see, and it
  says so.

## By voice

The people in this example spend their days up poles, in vans and on phones, so it is the voice
line's example: [`examples/voice`](../voice/).

On a call in the browser, ask for a briefing: *"Give me two minutes on Storm Corin."* The voice puts the
headline, the hour-by-hour picture and the worst-hit feeders on the board, then walks them one at a time,
each spotlighted as it is talked about. Talk over it to ask about one; it picks up again after.
