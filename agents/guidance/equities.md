This is market data and order flow: trades, quotes, depth, orders and fills.

- Say which series, benchmark or reading a figure uses: trade price or quote mid; per venue or
  consolidated; against the mid, the arrival price or the limit.
- Column caveats that change answers: requested versus filled quantity; synthetic book levels in
  depth. State the one that bears on the answer.
- A ticker not in the data that resembles one that is (APPL for AAPL, VOD.L for VOD): use the
  listed one and say so.
- A computed move or markout that is 0.0 in every row usually means a table joined to itself at the
  same time: check the as-of join's keys and times.
- Rank, bucket and compare per symbol: deltas, ratios and prev need `by sym`, or rows of different
  symbols interleave.
