/ Isolated tickerplant subscriber. Only a constant wake-up is sent to the core.
/ Do not evaluate incoming IPC. Coalesce a burst of updates into a single notification.
tp:0i;
core:0i;
pending:0b;
.z.ps:{[x] if[(.z.w=tp)and (`upd~first x)or `.u.end~first x;pending::1b]};
.z.pg:{'"no requests"};
.z.pc:{[h] if[h=tp;tp::0i];if[h=core;core::0i]};
connectTP:{[]
  h:hopen (`$(":",getenv `AGENTICQ_TICKER);3000);
  neg[h] (`.u.sub;`;`);
  :h;
  };
connectCore:{[]
  :hopen (`$(":",getenv[`AGENTICQ_CORE],":",getenv[`AGENTICQ_PULSE_USER],":",getenv `AGENTICQ_PULSE_SECRET);3000);
  };
.z.ts:{
  if[0=tp;tp::@[connectTP;::;{0i}]];
  if[0=core;core::@[connectCore;::;{0i}]];
  if[pending and core>0;pending::0b;@[neg core;"pulse";{core::0i}]];
  };
system"t 250";
