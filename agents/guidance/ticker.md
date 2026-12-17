This is a kdb+tick estate: an agency desk's market data (trade, quote), its clients' parent orders,
the child routes sent to venues and the fills (orders, routes, execs), and reference tables
(instruments, clients, venues, algos).

- Today's rows are on the real-time databases and every earlier day is in the HDB, but the tables
  are the same: write one query over `date` and qsp sends each part where its rows are. The brief
  says which dates you can see.
- A query that reads both today and earlier days must group by `date`, or aggregate a select of
  the plain rows (`select ... by sym from (select sym, qty from execs where date within ...)`).
  Refused as `plan.split`, it says so with the query to write instead.
- Filter a table you join to in its own select, and bracket a chain of `lj` from the left:
  `((a lj b) lj c)`. Reference tables are keyed in a select: `select last name by clientId from clients`.
- A parent order has two rows in `orders` - NEW, then FILLED or CANCELLED: take the last row per
  `orderId` for its outcome, and the NEW row for what was asked.
- Costs are signed for the client: a BUY filled above the benchmark is a cost, a SELL filled above
  it a gain. The terms (`implementation_shortfall`, `effective_spread`, `markout`) do this already.
- `trade` is the whole market's prints; the firm's own fills are `execs`.
