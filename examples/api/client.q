/ agenticq from q, over kdb IPC, as a user of the policy - a q client, a notebook, another service
/   q examples/api/client.q -port 8090 -user quant1 -pass demo     (with examples/run.sh equities running)
/ Every call is (`.agenticq;call;args), answered with its data or signalled with its refusal. The user
/ is the login: a gateway login may name another in args, and an admin login may make the admin calls

o:.Q.opt .z.x;
opt:{[k;d] $[k in key o;first o k;d]};
h:hopen `$"::",opt[`port;"8090"],":",opt[`user;"quant1"],":",opt[`pass;"demo"];
agq:{[c;a] h(`.agenticq;c;a)};

s:agq[`open;([client:"client.q"])];
-1"session ",s;

/ a query: the first rows, the full row count, what qsp ran, and a signed receipt
r:agq[`query;([session:s;query:"select vwap:size wavg price by sym from trades where date=2026.10.08"])];
-1"ran: ",r`rewritten;
show r`result;
-1"receipt: ",string r[`receipt;`id];

/ a refused query comes back as data: its code, kind, and the fixes qsp has already allowed
f:agq[`query;([session:s;query:"select n:count sym from select sym, s:size from trades where date=2026.10.08 where s>100"])];
-1"refused: ",string[f`code]," - fix: ",first f[`fixes]`query;

/ every number in an answer, looked for in the results it cites
c:agq[`check;([session:s;answer:"NVDA's VWAP was ",string[.01*floor .5+100*exec first vwap from r[`result] where sym=`NVDA],", AAPL's 999";receipts:enlist string r[`receipt;`id]])];
show select text, verdict from c`numbers;
exit 0
