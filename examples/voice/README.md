# agenticq by voice

A crew up a pole, a control engineer with both hands on a switching schedule, a welfare officer
driving between door knocks: they can't type, so they talk. This example puts agenticq on a phone
line, and on a radio page in the browser. Every question still runs as the person asking, under their
qsp policy, and every figure is still checked against its receipt.

> **At a desk, use the chat.** agenticq's own browser chat now talks: a mic beside the box, a
> **Speak** toggle that reads answers out, and a **call** mode for talking your data through, back
> and forth (the edge's `[voice]` section; `ui/README.md`). The gridops example has it on. This
> service is for where the chat can't go: a phone line, texts, and Teams. It keeps its own copies of
> the speech, narration and vocabulary code (`speech.py`, `narrator.py`, `vocab/`); the chat's voice
> has none of that - it is a realtime voice model in front of the agent.

```
  browser: the radio page          phone (Twilio)
  push to talk, speech in/out      caller id + PIN, speech in/out
           │                            │
           ▼                            ▼
  examples/voice/voice.py (:8095)  ── a question is a job: answered at once, worked in the background
           │  POST /api/agent (SSE), as the person, style "spoken"
           ▼
  agenticq edge ──▶ agenticq core ──▶ qsp ──▶ kdb+
```

## Latency: why there are jobs

agenticq takes 10 to 60 seconds to answer. It reads the policy, plans, queries through qsp, and
checks every figure. Ten seconds of silence on a phone sounds like a dropped call. So the voice line
never makes a listener wait in silence:

1. **A question is a job.** `POST /api/ask` returns at once with a job id and something to say
   ("On it."), and agenticq works in the background. Nothing waits on a connection the listener holds.
2. **The job narrates.** agenticq's event stream becomes short spoken lines saying what it is doing:
   *Checking what you're cleared to see. Looking at customer interruptions and the Priority Services
   Register for 14 November. That query wasn't allowed as written, so I'm reworking it.*
   - There is at most one line every 4 seconds. When several arrive together, the most telling one
     is said, and a setback outranks progress.
   - A heartbeat fills any silence longer than 12 seconds (8 on a phone).
   - After 40 seconds, the line offers to send the answer instead.
3. **It never speaks a figure before the answer.** An intermediate result is unchecked, and a
   listener can't tell it from the answer. Progress lines name tables and dates, never values.
4. **The answer is made for the ear.** agenticq is asked for a spoken lead (`"style": "spoken"`): one
   or two plain sentences, then the full answer for the screen.
   - IDs are said as what they are: `BRK_P2_F03_S007` becomes *substation 7 on feeder 3 from
     Brackenford primary 2*, and `INC_20261114_0027` becomes *incident 27 of 14 November*.
   - Dates are said in words, and markdown, receipt ids and tables are left out.
   - The full answer stays on the page, or goes by text.
5. **The check is spoken.** Only the figures just said are checked: *The figures I gave trace to the
   data.* If one doesn't trace, the line names it (*I couldn't trace 268 customers to the data*).
6. **Leave, and it still arrives.** A job outlives the connection that started it.
   - Event streams resume from where they stopped (`Last-Event-ID`).
   - A caller can say "text it to me" and hang up, or just hang up: the answer comes by text.
   - On the page, "Send it to me" posts it to your own Teams chat.

Measured on the gridops example, with gpt-5.5 and real questions:

| question | first spoken line | answer |
|---|---|---|
| a crew: the longest storm outage in my area | 0 s, then progress at 4 s | 15 s |
| control: which primary went over firm in the cold snap | 0 s, then progress at 4 s | 21 s |
| a crew, by phone: medically dependent addresses on my feeder | 0 s, then progress at 4 s | 29 s |
| welfare: who we failed to reach by phone in the storm | 0 s, then progress at 8 s | 67 s, after three heartbeats and the offer to send it |

## Run it

```bash
examples/run.sh gridops            # agenticq on the gridops example, port 8083
examples/voice/run.sh              # the voice line, http://localhost:8095/
```

Open http://localhost:8095/ in Chrome or Edge. Their speech recognition is built in; other browsers
can type. Sign in as one of gridops' people (password `demo`), then hold the button or Space and ask.

It needs only what agenticq already installs (`starlette`, `uvicorn`, `httpx`). To use it with
another example, point it at that example's edge and vocabulary:
`AGENTICQ_URL=http://localhost:8080 VOICE_VOCAB=... examples/voice/run.sh`.

## Who is asking

The voice line holds no data and decides nothing about access. It works out who is asking, and
agenticq and qsp do the rest:

| | how they're known | how agenticq is told |
|---|---|---|
| the page | their agenticq name and password, checked against agenticq's `/info` | `AGENTICQ_AUTH_MODE=basic` (default): their own credentials, held only while their questions run |
| a phone call | caller id **and** a PIN, from `people.json` (`voice.py hash-pin 4821` makes the hash) | `AGENTICQ_AUTH_MODE=header`: the voice line is agenticq's trusted proxy (`[auth] header`, `proxies`) and names the user |

A caller id alone is not enough, because caller ids can be spoofed: the PIN is required, and a call
ends after three wrong ones. For a local demo in basic mode, `AGENTICQ_PASSWORD=demo` lets phone
callers through, since every person in `run.sh` has that password.

Answers go only to the asker: a text to the phone registered for them in `people.json`, or their own
webhook. A webhook is a Teams Workflows URL for a chat only they read. Never use a shared channel's:
the answer was written under their policy, not the channel's.

## The phone line

With a Twilio number, set its voice webhook to `https://YOUR-HOST/twilio/voice` and its status
callback to `https://YOUR-HOST/twilio/status`, then run:

```bash
VOICE_PUBLIC_URL=https://YOUR-HOST TWILIO_ACCOUNT_SID=AC... TWILIO_AUTH_TOKEN=... TWILIO_NUMBER=+44... \
VOICE_PEOPLE=examples/voice/people.json AGENTICQ_AUTH_MODE=header examples/voice/run.sh
```

A call goes like this:

1. The line checks the caller id, asks for a PIN, then says "Go ahead".
2. Speech is recognised with hints from the vocabulary: depot names, terms.
3. While a question is worked, its narration is said, and the caller may cut in with "cancel" or
   "text it to me".
4. Follow-up questions continue the same conversation. "Say that again" repeats the answer.

Every Twilio request is signed (`X-Twilio-Signature`); unsigned ones are refused unless
`VOICE_TWILIO_INSECURE=1`, which is for a local test only.

## Settings

| variable | default | |
|---|---|---|
| `AGENTICQ_URL` | `http://localhost:8083` | agenticq's edge |
| `AGENTICQ_AUTH_MODE` | `basic` | `basic` or `header` (above) |
| `AGENTICQ_AUTH_HEADER` | `X-Forwarded-User` | in header mode |
| `AGENTICQ_MODEL` | the edge's default | |
| `VOICE_PORT`, `VOICE_HOST` | `8095`, `127.0.0.1` | |
| `VOICE_VOCAB` | `vocab/gridops.json` | how this domain's tables, terms, ids and units are said |
| `VOICE_PEOPLE` | `people.json`, if present | phones, PIN hashes, webhooks (`people.example.json`) |
| `VOICE_PUBLIC_URL` | | as Twilio and text-message links reach this service |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_NUMBER` | | the phone line and texts |
| `VOICE_OPENAI_KEY` | `OPENAI_API_KEY` | OpenAI speech: gpt-4o-mini-tts out, gpt-transcribe in. Audio and the words said go to OpenAI |
| `VOICE_VOICE` | `marin` | the voice (`cedar`, `ash`, `coral`, ...) |
| `VOICE_TTS_MODEL`, `VOICE_STT_MODEL` | `gpt-4o-mini-tts`, `gpt-transcribe` | |
| `VOICE_FIX_MODEL` | `gpt-5.4-mini` | puts misheard words right from the conversation (below); empty for none |
| `VOICE_PHONE_VOICE`, `VOICE_TTS_LANG` | `Polly.Amy-Neural`, `en-GB` | the phone's voice when there is no OpenAI key, or no `VOICE_PUBLIC_URL` for Twilio to fetch audio from |
| `VOICE_TEXT_ON_HANGUP` | `1` | a caller who hangs up mid-question gets the answer by text |

## A new domain's vocabulary

`vocab/gridops.json` is all the voice line knows of gridops:

- **tables:** how each table is said in a progress line (`psr` is *the Priority Services Register*).
- **terms:** how each business term is said.
- **ids:** regular expressions over IDs, with templates for saying them, and **codes** for the parts
  (`ASH` is *Ashmere*).
- **words:** units and abbreviations (`MVA`, `CML`).
- **hints** and **glossary:** names and words a transcriber should expect.
- **org:** who the organisation is, for the transcriber's prompt.

## Hearing it right

A transcriber hears sounds, and a domain's words are not the ones it expects: *"what effects did the
audience have on the rest of the system"* was *"the outage"*. So what is said is heard with context:

1. The transcriber's prompt carries the vocabulary - places, assets, terms - and the conversation so
   far ("Asked: which feeder had the longest outage during Storm Corin?"). Names come back spelt right.
2. A small model (`VOICE_FIX_MODEL`) then reads the transcript against the same context and lists the
   words it thinks were misheard. It proposes; `apply_changes` decides. A change is made only when it
   looks like a mishearing: a short phrase that is in the transcript, not a common word, keeps every
   number, doesn't only add or drop words, and **sounds like** what it replaces (spelt much the same, or
   the same consonant sounds: *audience/outage*, *karen/Corin*, *sea m l/CML* pass; *effects/impact*,
   a rewording, does not). Anything that fails leaves the transcript as heard.
3. The person sees what was changed (`heard "the audience" → "the outage"`), so a wrong fix is caught.

Measured on the gridops vocabulary: about 0.6 s for the fix, on top of about 0.9 s to transcribe.

A trading desk's vocabulary would say `NVDA` as *Nvidia* and `bps` as *basis points*. `narrator.py`
holds the rules, with no I/O, and is tested on its own.

## Tests

```bash
.venv/bin/python -m pytest -q examples/voice
```

The tests run against a fake agenticq edge, so they need no q and no model. They cover:

- the narrator's pacing, priorities, heartbeats and spoken check;
- making text speakable;
- sign-in, jobs, resumable streams, cancelling and its effect on agenticq;
- that one person cannot see another's jobs;
- a whole phone call, "text it to me", hanging up mid-question, signatures and PINs.
