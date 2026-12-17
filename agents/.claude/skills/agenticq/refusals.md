# Refusals and what to do with them

A refused `query` or `term` comes back with `status` not `ok`, and these fields:

| Field | Meaning |
|---|---|
| `code` | The rule broken, e.g. `partition.fullscan`, `columns.unknown`. Look it up with `rules`. |
| `kind` | `permission`, or a mistake in the query: `shape`, `limit`, `runtime`. |
| `subject` | The table, column or function the refusal is about. |
| `reason` | qsp's message, in words. |
| `fixes` | Corrected queries qsp has already allowed **as this user**: each `{code, what, query}`. |
| `didyoumean` | For `columns.unknown` and `tables.unknown`: names you may read that are close to the one refused. |
| `tableswith` | For `columns.unknown`: the tables you may read that have the column. It is real, but not in the table you read it from: join one in. |
| `repeat` | Set when you already sent this exact query and it was refused. |
| `applied` | Fixes the server applied for you, when the client is allowed autofix. |
| `at` | For q's own errors, when the data is in agenticq's process: the part that failed, with a caret under it. |
| `step`, `line`, `statement` | In a script: the line that failed. `step` is its name, or `final` for an unnamed last line; `line` counts from 1; `statement` is the line as you wrote it. |
| `steps` | In a script: the steps before the failing line, which ran, each with its rows and receipt. |

## By kind

- **`permission`**: the user may not see the table, column, function or rows asked for
  (`columns.unknown`, `tables.unknown`, `rows.mingroup`, `functions.notpermitted`, and
  `refusals.other` for a message qsp does not recognise). This is final. Tell the user what they
  cannot see, and answer the part they can. Never rewrite the query to reach the same data another
  way. agenticq never offers a fix for a permission refusal.
- **`shape`**: the query can be written another way that reads the same data. Send
  `fixes[0].query` as it is unless it changes what you meant. With no fix, read `reason` and
  `rules`, correct the query, and send it again. Keep going until it runs.
- **`runtime`**: qsp allowed the query and q failed running it. Fix the q and send it again.
  - `q.name`: q could not find the name in `subject`. Usually a keyed join whose key is not a
    column of the left table, or a column an earlier step or inner select did not keep. Joins
    chained on one line run right to left: in `a lj b lj c`, `c` is joined onto `b` first.
  - `q.type`, `q.length`, `q.rank`: mixed types or mismatched lengths. Check the column types in
    `brief`, and use `in` to compare a column with a list.
  - `q.stop`, `q.wsfull`: the query ran too long or needed too much memory. Narrow the dates and
    symbols, filter both sides of a join first, and aggregate before joining.
- **`limit`**: the query reads or returns too much (`results.maxrows`, `size.toobig`,
  `maxpartitions.toomany`). Narrow the dates, aggregate in q, or check with `estimate` before
  trying again. For `rate.limit`, wait.

## In a script

A script is named steps, one to a line (or separated by `;`), then a last line that uses them.
Each step runs on its own first, so a refusal names the line that failed: `step`, `line` and
`statement`. The steps in `steps` ran.

- Change only the line that failed and send the whole script again. The steps that ran are cached,
  so resending them costs little.
- A fix offered for a failed step is that one statement with the earlier steps written in. Make
  the same change to that line in your script, rather than sending the fix in its place.
- A refused script has no result. Don't report figures you didn't get back, and don't cite the
  receipts in `steps` as if they answered the question. To report one step, run it as a query of
  its own.

## The mistakes agenticq can fix for you

agenticq rewrites the query for these codes and offers the result only if qsp allows it:

| Code | What was wrong | The fix |
|---|---|---|
| `partition.fullscan` | The partition bound is not first in `where` | Moves `date=...` / `date within ...` to the front |
| `nesting.stray` | A trailing `where` after a nested select | Puts the condition where it belongs, or wraps an outer select |
| `nesting.by` | SQL-style `by` after `from` | Moves `by` before `from` |
| `columns.shadowed` | An alias that shadows a server global (`px`) | Renames it (`px_`) |
| `columns.reserved` | A q keyword as a column name (`fills`) | Renames it (`fills_`) |
| `columns.notinscope` | A column an inner select dropped, or one read in the same `update` that defines it | Keeps the column, or splits the `update` in two |
| `q.nyi` | Something q cannot do on a partitioned table directly (`exec`, `select[n]`) | Wraps a plain `select` first |
| `q.type` | `x within (col1;col2)` | `(x>=col1)&x<=col2` |
| `language.invalid` | A select that also lists a column its `by` gives (`select date, x by date from t`), or `by` after `from` | Drops the duplicate, or moves `by` |
| `language.head` | `select[n;>;col]`: the sort written as two items | `select[n;>col]` |

## When it runs but is wrong

- `rows` is 0, or a figure is `0n`: check the dates are inside `brief`'s visible dates for that
  table, and that the symbols exist (`plan` reports `nodata` and `outsidedates`).
- `truncated: true`: you saw only the first 100 rows. Aggregate in q.
- `plan` verdicts: `ok`, `filtered` (the user sees some rows only; say so), `notgranted` (decline
  that part), `outsidedates`, `nodata`.
