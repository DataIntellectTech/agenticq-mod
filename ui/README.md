# agenticq browser cockpit (`ui/`)

Zero-build, strict-CSP (`default-src 'self'`), self-hosted web cockpit, served by the edge (`src/agenticq/edge/`). The agent runs on the server: the page sends a question on the websocket (`{op:"agent", question, session, model, report}`) and draws each step it is told of - tool calls and results, the answer, the report, the check. `{op:"cancel"}` stops it. The page holds no prompt and calls no model.

## Files

| File | Purpose |
|---|---|
| `index.html` | App shell: topbar with the logo, search trigger (Ctrl+K or Cmd+K) and a settings menu for account, theme and connection details, floating-island sidebar (`Chats`, `Desk`, `Workspace`, `Policy`), a monitor chip in the topbar, chat canvas, slide-in Provenance Inspector, composer, Command Palette, mobile drawer scrim. Icons are `<i data-icon="name">` placeholders hydrated by `chat.js` |
| `style.css` | **Aurora Vault** design system: dual theme (**Ink & Iris** dark / **Porcelain & Indigo** light) as CSS tokens on `:root`, animated aurora backdrop, glass islands with gradient hairline edges, iridescent `@property --spin` conic borders, execution-trace timeline, `prefers-reduced-motion` support, responsive layout (off-canvas sidebar ≤900px) |
| `desk.js` | The call's board tools (`Desk`): chart validation, annotations and indicators, replay, saved boards, reports, slides and workbooks, background and scheduled analyses, and boards sent to and from colleagues. Talks to `POST /api/desk` |
| `companion.js` | Local WebGL 2 particle cloud with audio-driven waves, reduced motion and a CSS fallback |
| `stage.js` | Responsive chart layout, per-view sizing, voice position and workspace geometry |
| `workspace.js` | The focused view's shared state on a call (`Workspace`): series, selection, zoom, layers, and the local layout check |
| `chat.js` | WebSocket + HTTP fallback client, the agent's events drawn live, the page (from the server's presenter), Apache ECharts 5.6 renderer, sortable/filterable result tables, Provenance Inspector, grouped Command Palette, inline SVG icon set (`ICON_PATHS` / `icon()`), per-step and per-turn timers |
| report v3 (`chat.js`) | The presenter's page (`version: 3`, `report_doc.py`): `renderReportV3` draws a kicker, headline, dek and stats, then the body in reading order - the answer's blocks, figures (`figureV3`, numbered, with title, caption, PNG/CSV and receipt), headings, notes. A `right`/`left` figure and the paragraphs after it are one `.rv3-pair`: floated, or `is-balanced` (two columns) when the text is shorter than the figure (`balance()`, re-run on resize); stacked under 620px. `[[fig:id]]` and `see` become links that light up and scroll to their figure |
| report v2 (`chat.js`) | The presenter's page (`version: 2`): `renderReportV2` draws a title, sections and rows on a 12-column grid (`--span`), blocks `lead`, `kpis` (claims, sparklines), `text`, `chart` (`buildV2`: bar, hbar, line, area, combo, scatter, heatmap, donut, with `highlight`, `marks`, `refLines`), `table` (`tableV2`: sortable, `bars`, `highlight`, CSV), `callout`, `method`. Claims `[[c1]]` become chips that open their receipt. v1 reports (saved chats) still draw |
| stage strip (`chat.js`) | `onStage`: the `stage` events as a strip - Answer, Review, Report - and the reviewer's verdict. A `dryrun` card shows each step checked (passed, refused with its reason, blocked) and its size |
| `signin.html`, `signin.js` | The sign-in page, with `users_file` sign-in: the edge fills in its message and the name given, the script keeps the chosen theme and stops a second submit. Served without a login, as are `style.css`, the logo and the fonts |
| `di-logo.svg`, `favicon.svg` | Data Intellect's logo. The page draws it as a CSS mask over `currentColor` (`.di-logo`), so one file serves both themes; the favicon picks black or white by `prefers-color-scheme` |
| `fonts/inter-var.woff2` | Self-hosted Inter Variable font (48 KB, weights 100-900) |
| `fonts/jetbrains-mono-var.woff2` | Self-hosted JetBrains Mono Variable font (40 KB, weights 100-800) |
| `vendor/echarts.min.js` | Self-hosted Apache ECharts 5.6.0 (no external CDN requests) |

## What the page draws

The agent runs on the server (`src/agenticq/agent/`); the page draws what it sends.

1. **The agent's work.** Live steps appear above the answer. Completed traces move below it and collapse unless a step is open, refused or flagged. Each `tool_call` and `tool_result` event becomes a card on the trace - a
   `dryrun` card shows each step checked (passed, refused with its reason, blocked) and its size;
   every `status: "ok"` result is kept in `state.turnResults` by its receipt id, for the page to draw
   from. `stage` events light the strip: Answer, Review (when the reviewer is on), Report.
2. **The page**, when the **Report** switch (in settings on smaller screens) is on (`report: true`): the presenter's report v2
   (`{"version": 2, "title", "subtitle", "sections": [{"heading", "rows": [{"blocks": [...]}]}]}`),
   which names only real receipt ids and column names - the page draws every chart and table from
   the receipts' own rows, so **charts never plot invented numbers**. The `check` event traces every
   number in what the reader sees. Saved chats with a v1 report (`{"blocks": [...]}`) still draw.

## Voice

With the edge's `--voice` (`[voice] enabled = true`), `/info` carries `voice: {voices, voice, speed, call}`
and the page offers three ways to talk to the agent. All three are the chat's own turns: every answer,
table, report and receipt lands in the chat as if typed.

| Control | What it does |
|---|---|
| **mic** (beside Send) | Click, ask, stop talking: it sends. Click again to send at once, or hold it while you talk. The audio goes to `POST /api/voice/transcribe?session=`, transcribed with the conversation so far as context, and the question is sent with `heard: true`: the agent is told it was spoken (style `heard`) and reads a misheard word by its sound and the data's own names - no word lists |
| **Speak** (beside Report or in settings) | Each answer is read out. The turn asks for `voice: "answer"`: the agent leads with a short spoken version (style `spoken`), and the edge sends it as a `speak` event with its audio. **Listen** on the turn plays it again |
| **call** (phone, beside the mic) | Back and forth with GPT-Live (the models file's `call`: `gpt-live-1.1` as shipped), which hands the work to a backend model (`call_backend`: `gpt-6.2-sol`) in front of the analyst. Talk over it any time, or tap the cloud. **Show chat** keeps the call going in a bar over the chat |

### The call

Four parts:

- **The voice** - GPT-Live, a full-duplex speech model, connected browser to OpenAI over WebRTC
  (`POST /api/voice/call`: the edge sends the page's SDP offer to `/v1/live/sessions` with its own key and
  the session - `voice/call.py` - and returns the answer; audio never passes through the edge). It
  listens while it talks and decides itself when to speak, so there is no turn detection to tune. It
  handles hello, thanks and "say that again" itself, and delegates anything about the data or the screen.
  Its prompt, built per person from their own brief, says how it sounds and when it delegates.
- **The backend** - a Responses model run by OpenAI for the session (Responses delegation), with the
  call's tools. Each tool call arrives at the page, runs there, and its result goes back; the backend
  returns a few facts and the voice says them in its own words. Its prompt holds the procedures:
  editing, briefings, live views, the desk.
- **The analyst** - the agent with call context: `ask_data` becomes a chat turn (marked as asked on the call,
  with what was said under it), run as the signed-in person, every figure receipted.
- **The conductor** - this page, in plain code (the call block of `chat.js`), because its choices are
  about timing. It hands each finished `[answer]` to the backend, which draws what was asked and returns
  the takeaway; gives the voice `[working]` notes from the turn's tool calls when there is a gap worth
  filling (a few seconds after anything was said, only with something new, at most twice per question) as
  commentary it says in its own words; and checks the figures the voice actually said (`check` against
  every receipt of the call, so a figure from an earlier answer traces), cueing a `[check]` correction
  for one that does not. A new question replaces the one being worked on; `stop_asking` stops it. GPT-Live
  sends no event when its audio starts or stops: the page reads that from the voice's own audio level. A
  call left quiet for three minutes (fifteen with a live view up) gets an `[idle]` "still there?", and
  ends 45 s later if nobody answers; the call's settings set its limit in minutes (60 by default, 0 for none).

The voice speaks as one "I" with the analysis behind it ("I'm checking the storm day"), and its captions
show only the sentence being said. **Voice** on the call picks one of the voices (▶ plays a
sample, `GET /api/voice/sample?voice=`); picking one mid-call opens a new session in that voice, told what
was said and done so far - GPT-Live can't change a voice once the session has started.
**Reasoning** sets the backend's reasoning effort, and changes it mid-call.

**On screen.** The voice has tools that act on the page, not the data:

| Tool | Does |
|---|---|
| `ask_data {question, show?, briefing?}` | a chat turn; `show` says they want to see it, and the `[answer]` lists the turn's results (R1, R2, ... with their columns). `briefing` asks the analyst for the topic from two to four angles (style `briefing`: headline, over time, drivers, what stands out), one small chart-ready result each |
| `present {title, steps: [{...view, point}]}` | a briefing, walked: the board is cleared and the steps put up, then the conductor spotlights each in turn and cues a `[present]` line for its point, moving on once it has been said and heard out. Talking over it pauses the walk; it picks up again after 5 s of quiet unless the voice resumed or stopped it. ‹ ❚❚ › ■ on the board's bar steer it too |
| `tour {action, view?}` | resume, next, back, goto, pause, stop the walk-through |
| `live_view` | Create a server subscription from a view or a result. Each user can run 12, with intervals of 1–3600 seconds and cooldowns of 0–3600 seconds. Use list, history, pause, resume, modify, acknowledge or cancel. Closing a view detaches it. A monitor watches every row of its result (up to 10,000); a time series sends the chart its latest 100. One that fails - refused, a column gone, too many rows - stops: its badge says STOPPED, the Desk tab gives the reason, and the voice says so |
| `desk {action, ...}` | the board's other tools: annotations, indicators, zoom and link, replay, undo, save/load boards by name, report/slides/workbook downloads, alert modes, background and scheduled analyses and the inbox, and `share` / `shared` / `open_shared` - a board to or from a colleague (below) |
| `show_view {result, kind, x, y, series, title, sort, limit, highlight, ..., place, view}` | a view on the board - any of the report's chart kinds, a table or KPI boxes, drawn by the report's own renderers from the receipted rows: the voice picks columns, never figures. `place: "add"` puts it beside the rest ("also", "next to it", several asked at once); `"replace"` puts it in place of one (`view`, else the last) |
| `compose_board {items, columns?}` | Add multiple charts or text tiles in one undoable operation. Chart items use the same fields as `show_view`. |
| `write_text {text, title?, view?, position?, size?}` | Add a note or update an existing note by ID. Positions start at 1. |
| `edit_layout {columns?, order?, sizes?, auto_fit?}` | Set equal columns, arrange view IDs in reading order, or provide a list of view and size pairs. |
| `change_view {view, ...}` | one view, only what changes: "make the second one a donut", "top five", "highlight Brackenford" - no new data run |
| `view_action {action, view}` | PNG or CSV download, save the data to the workspace (as policy allows), close; `view: "all"` for every view; bigger or smaller for the focused view or the specified views |
| `workspace_files`, `screen {show}`, `end_call` | list the workspace; show the chat or the call; hang up after a goodbye |

When voice calling is available, choose **Call** in the header of an open board to discuss it.
Hanging up returns to that board with its current edits. A board created during a call still
closes when the call ends.

The workspace fills the page with up to eight views. On wide screens one main plot can sit beside
two supporting plots. Choose **2 columns** to arrange four views in a 2 by 2 grid. Set a tile to
**Full width** to give it its own row. Use **+ Note** for written commentary. Drag a view ID or
focus it and use the left and right arrow keys to reorder. **Reset fit** restores automatic sizing.
Switching to chat keeps charts mounted.

Saving or sharing preserves the displayed grid, reading order and relative sizes. On very small
screens, scroll across the grid or choose **Auto grid** to reflow. Older four-view boards with
no layout open in two columns.

The voice cloud breathes while listening, curls inward while thinking and ripples with speech.
Interrupting disperses the particles briefly. Once charts appear the cloud moves into the strip below
the plots. Captions follow the audio and fade. Call controls stay put as chart focus changes.
**Voice position** selects either side or follows the focused view.
The voice can call `inspect_workspace` for the viewport and bounds of each view and its own
`VOICE` control. `edit_layout` accepts `size` (auto, compact, standard, large or wide) and
`dock` (auto, left or right). Local label checks and permitted image reviews can expand a crowded
view once on small automatic boards. They leave explicit and restored layouts alone. A board image identifies the voice with a synthetic
marker and includes no caption text.

A bad spec (a column the result hasn't got, a text column as a measure) comes back to the voice as an
error naming the columns, and it tries again; nothing on screen changes until a spec draws.

Starting a call, or a chat's first question, closes the side drawer for the room.

Saved settings take precedence. The timing readout measures first audio from the last word heard.
The voice, the reasoning effort and the read-out speed are kept in `localStorage`; a call's voice sets its own pace.

## Report v2 blocks

Each block has a `span` (1-12): a row is a 12-column grid, one column under 900px.

| Block | Key fields | Drawn as |
|---|---|---|
| `lead` | `text` | The answer, large |
| `kpis` | `items: [{label, value or claim, sub, tone, spark}]` | Metric cards (`accent`, `ok`, `bad`, `warn`, `muted`), with an optional sparkline from a receipt |
| `text` | `md` | Prose beside the chart it explains |
| `chart` | `kind, receiptId, x, y[], series, title, caption, unit, format, highlight, marks, refLines, sort, limit, stacked` | `buildV2`: bar, hbar, line, area, combo, scatter, heatmap, donut - gradients and glow on hover, the highlighted categories in the accent, labelled marks, reference lines, a takeaway title and a caption |
| `table` | `receiptId, title, columns, labels, formats, sort, limit, bars, highlight` | `tableV2`: sortable, in-cell bars, highlighted rows, CSV |
| `callout` | `tone, title, text` | A caveat, a trap, a refusal, an open review issue |
| `method` | `md` | How it was worked out, collapsed |

Every ECharts card includes:
- Live `ResizeObserver` (instant reflow when toggling Sidebar or Provenance Inspector)
- Live Dark / Light theme re-skinning (`rethemeCharts()`)
- 2× retina **Save PNG** button in the top-right toolbox
- Clickable **receipt source link** opening the right-hand **Provenance Inspector**

## Design System Notes

- **Tokens:** every colour is a CSS custom property on `:root` (dark), overridden by `:root[data-theme="light"]`. ECharts colours mirror these tokens in `chartTheme()` in `chat.js`, so keep the two in sync.
- **CSP:** the page is served with `default-src 'self'`. Don't use `data:` URIs in CSS (they're blocked). Icons are inline SVG built by `icon(name)` or hydrated from `<i data-icon>`.
- **Execution trace:** each tool call is a `details.tool-card` on a timeline. Its node colour follows the status pill (`pill-ok` / `pill-warn` / `pill-bad` / `pill-accent` = running) via `:has()`.
- **Spotlight:** add class `spot` to any card to get the pointer-following highlight.
- **Icons:** add an entry to `ICON_PATHS` (24×24 stroke paths, Lucide-style), then use `icon("name")` in JS or `<i data-icon="name"></i>` in HTML.

## Adding a New Chart Component

1. Add the kind to the presenter's prompt (`src/agenticq/agent/prompts/presenter.md`) and to `KINDS` in `report_schema.py`, with any check it needs in `block_errors`.
2. Implement `v2<Name>(c, res, t)` returning an ECharts option object (optional `_h` for its height).
3. Register it in `buildV2(c, res, t)`.
4. Verify syntax with `node --check ui/chat.js`, and draw it in a browser.

### Voice desk

Open `docs/voice-lab.html` as a standalone file in a browser for 31 worked checks on the largeequities
example (`examples/run.sh largeequities`), in seven chapters: the call itself; INTC's quote-led gap
on 6 October; an algo league table that reverses like for like (the investigation room's challenge,
what-if, save and watch); account A7's edge, which survives every challenge, replayed with and
without a reporting delay; a board handed to llmu4 and refused to llmu3; a steward's policy rehearsal
(`python -m agenticq.impact`); and clean-up. Each check is a line to say and the answer to expect,
every figure checked through qsp as the login named. `docs/voice-lab-classic.html` keeps the earlier
55 checks on the ticker example (live monitors, the Desk, exports). The docs site carries both
(`python3 docs/site/build.py` copies them to `dist/`, their scripts split out to pass the edge's
content security policy), so with `[edge] docs` set the lab is at `/docs/voice-lab.html`, linked
from the site's sidebar.

`docs/investigations-lab.html` asks whether the investigation room is worth keeping: nine A/B tests,
each run as plain chat first and then in the room on the same question, scored and judged by the
rule (the room wins on a better conclusion, or the same one in a quarter less time; a tie goes to
plain chat), eight negative tests, and a Decision chapter that applies the keep, cut back or drop
rules as you score. Results stay in the browser; New run clears them, Run log exports them.

The voice tool definitions live in `src/agenticq/voice/call.py`. The board calls
`ui/desk.js` for validation, layers, replay and downloads. The authenticated
`POST /api/desk` endpoint handles definitions, boards sent to colleagues and scheduled
briefings. Use a single edge process for scheduling and signalling. Saved
board definitions live under `AGENTICQ_DESK_DIR` (default `~/.agenticq/boards`).
Use separate private directories per deployment. Query text, labels and questions
can contain confidential information. Saved definitions are rerun as the current
user. No new q gateway permissions or Python dependencies are needed.

Run `python tests/run_desk_browser.py /path/to/chrome` from the repository root
for the browser fixture and `python -m pytest -q tests` in the project environment
with q on PATH and the KX modules on QPATH. The fixture does not send audio or
contact a model. Exercise those with two separate signed-in accounts and the guide
(its Handoff cards walk sending a board: to a colleague whose policy differs, from a saved board, by voice).

### The desk tab

What runs for a person without them asking each time is on screen, in the sidebar's **Desk** tab:

- **Monitors** - each with its condition, state (live, paused, error with its reason, starting), how
  often it runs, when it last ran and alerted, and the view it is on screen as; Pause or Resume,
  Edit (interval, cooldown) and Cancel. They keep running on the server after a hang-up.
- **Alerts** - the latest fifty, each with its source receipt. New ones are flagged on the tab and on
  the topbar chip until the desk is opened (the newest seen is kept per login on this device).
- **Background results** - background and scheduled analyses (`/api/desk` inbox): running or every N
  minutes, done or failed, the question, the answer (first line, open for the rest) and its
  receipts; Stop for one still running. Refreshed every 30 s while the desk is open.
- **Saved boards** - Open puts a board's charts back on screen, each query run again as you, and
  reattaches its monitors if they still run (by the id saved with the board); Delete; **Save
  current** saves what is on screen.

The topbar chip shows how many monitors run, a green beat while any is live, amber when q is
unreachable, and a dot for new alerts; it opens the desk. **Workspace** (was Files) lists the results
saved to the workspace, with a count and Refresh.

### Sending a board to a colleague

A board on screen - or a saved one - can be handed to another signed-in person: **Send** on the call,
**Send current** or a saved board's **Send** in the Desk tab, the palette's *Send the board on screen
to a colleague*, or asking the voice ("send this to trader2, tell them to look at 10:25").

- **Sent content** includes layout, queries, chart settings, original questions, row counts and
  all written text. Notes are shared verbatim, including any figures written in them.
  Result rows and monitors stay with the sender.
- **Shared with you** in the Desk tab lists incoming boards. Opening a board runs each query
  under the recipient's permissions and creates new receipts. Differences in row counts are
  reported. Notes are labeled as commentary and do not get receipts.

The edge checks the login exists (the core's `isuser`) and refuses to send to yourself. Each person
keeps the newest 50 boards sent to them, in their private directory under `AGENTICQ_DESK_DIR`; a page
asks for new ones every 20 s while in view. The query text, titles, questions and note are what the
recipient reads - write the note accordingly. `tests/test_desk.py` covers the server side.

### Shared call workspace

The browser runs chart edits in `ui/workspace.js` and `ui/desk.js`. Voice settings
start with low reasoning effort, automatic semantic turn detection, near-field
filtering and normal speed. Saved device settings take precedence. The settings
panel reports the time from the speech-stop event to initial audio, local edit
processing, analyst turnaround and optional image review separately. A slow
turn detector can add delay before the first timer starts.

The focused view carries the series, selection, source question, receipt, zoom
and layers. The voice gets debounced changes. The analyst receives bounded
context on call questions only. A preference can persist per login on this
device after a confirmation. Other investigation context ends with the call.

Use `add_indicator` or `add_pane` to reuse the current receipt. Bollinger bands
use a 20-bucket mean and two population standard deviations by default.
Price, volume, returns, spread, RSI and MACD have separate scales. VWAP needs
exact bucket VWAP and summed size. A missing field can be queried using
`ask_data.edit_view` on a static view. The replacement must preserve the old
timestamps and price values. Adding a column to a live query requires a new
data source. Local overlay changes keep the existing live subscription.

### Optional chart images

Local checks run after rendering with image sharing off. To enable image
controls, add the approved logins to `[voice].vision_users` as a comma-separated
string and restart the edge. An individual image sent to the voice provider
requires confirmation. The edge logs the permission request and the browser
sends the JPEG over the existing call channel.

For background review, configure `vision_model` with an image-capable Chat
Completions model that supports JSON output. By default the reviewer uses the
voice provider root and credential. A separate provider needs `vision_url`
without a /v1 suffix and its own `vision_key` if authentication is required.
See `agenticq.example.toml`. The user opts in for each call. Local chart edits
can trigger a delayed review. A board or report composite requires a review
request. Report scope uses up to eight mounted, visible charts from the last
available report. It cannot inspect surrounding prose or an exported file.

Only chart canvases and limited layout metadata are included. The browser
blocks common sensitive field names. This is a heuristic. Axis labels,
annotations and values can still identify people or reveal confidential data.
Enable this only for users and providers approved to handle that data. Edge
logs record the request and issue codes without storing the image. Provider
retention is separate. The login allowlist controls the supplied UI and edge
review endpoint. It cannot restrict a custom client on a direct WebRTC link.
