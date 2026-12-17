/ di.agenticq.backend - the qsp agenticq points at
/   b:new[d]                  d: ([host;port;login;pass]), a qsp server, logged in to as a gateway
/   call[b;op;args;cb;async]  run op with args, then cb[(1b;value)] or cb[(0b;refusal)]
/   callsync[b;op;args]       the same, waiting: (1b;value) or (0b;refusal)
/ agenticq reaches data only through qsp, and only through this: a message to a qsp server, sent
/ as a gateway login that names the user. Where the data is - in that process, behind a gateway
/ it evaluates at, or across an estate its compiler plans for - is qsp's business, and every op
/ means the same either way. agenticq's process holds no data: a fault in it cannot read any.
/ The answer is (1b;value), or (0b;the refusal as data) - reason, rule, code, kind, subject.
/ Calls go synchronously, or, with async set, as qsp's (`.qsp.async;id;msg): cb then runs when the
/ reply arrives, and this process serves others meanwhile

qsp:use`di.qsp;
lg:use`..logs;

/ ------------------------------------------------------------------ the ops
/ name -> the message, from args: a dictionary of u, the user; q, a query; and the rest by op
ops:(`symbol$())!();
ops[`brief]:{[a] (`.qsp.api;`brief;a`u)};
ops[`validate]:{[a] (`.qsp.api;`validate;a`u;a`q)};
ops[`estimate]:{[a] (`.qsp.api;`estimate;a`u;a`q)};
ops[`explain]:{[a] (`.qsp.api;`explain;a`u;a`q)};
ops[`locate]:{[a] (`.qsp.api;`locate;a`u;a`q)};
ops[`history]:{[a] (`.qsp.api;`history;a`u;a`n)};
ops[`term]:{[a] (`.qsp.api;`term;a`u;a`term;a`args)};
ops[`runr]:{[a] $[(::)~a`ctx;(`.qsp.execasr;a`q;a`u);(`.qsp.execasr;a`q;a`u;a`ctx)]};
ops[`receipt]:{[a] (`.qsp.api;`receipt;a`id)};
ops[`verify]:{[a] (`.qsp.api;`verify;a`receipt)};
ops[`rules]:{[a] (`.qsp.api;`rules)};
ops[`primer]:{[a] (`.qsp.api;`primer)};
ops[`functions]:{[a] (`.qsp.api;`functions)};
ops[`version]:{[a] (`.qsp.api;`version)};
ops[`users]:{[a] (`.qsp.api;`users)};

/ ------------------------------------------------------------------ a backend

new:{[d]
  if[not 99h=type d;'"agenticq: a backend is ([host;port;login;pass]): the qsp server, and the gateway login agenticq gives it"];
  if[count m:`port`login except key d;'"agenticq: a backend needs ",", " sv string m];
  b:([host:$[`host in key d;d`host;"localhost"];port:`long$d`port;login:d`login;pass:$[`pass in key d;d`pass;""]]);
  if[not -11h=type b`login;'"agenticq: the backend's login is a symbol: a gateway login of the policy"];
  if[not 10h=type b`host;'"agenticq: the backend's host is a string"];
  :b;
  };

/ ------------------------------------------------------------------ the connection
/ one connection per backend, opened on first use and again after it drops

handles:()!();
addr:{[b] :`$":",b[`host],":",string[b`port],":",string[b`login],":",b`pass;};
connect:{[b]
  a:addr b;
  if[a in key handles;:handles a];
  h:@[hopen;(a;5000);{[b;e] '"agenticq: cannot reach qsp at ",b[`host],":",string[b`port]," as ",string[b`login]," (",e,")"}[b]];
  .z.m.handles[a]:h;
  :h;
  };
dropped:{[w]
  / .z.pc's part: forget a closed handle, and fail every call still waiting on it
  if[not w in value handles;:()];
  .z.m.handles:(where handles=w) _ handles;
  fail[;"qsp closed the connection"] each where w=waitingon;
  };

/ ------------------------------------------------------------------ async replies
/ calls waiting for (`.qsp.reply;id;answer): id -> callback, the handle it went on, and when

pending:(`long$())!();
waitingon:(`long$())!`int$();
sentat:(`long$())!`timestamp$();
nextid:0;
forget:{[id] .z.m.pending:(enlist id) _ pending; .z.m.waitingon:(enlist id) _ waitingon; .z.m.sentat:(enlist id) _ sentat;};

/ run callback cb on answer a. One that fails is run again on the failure, so the call it serves
/ is still answered - a request would otherwise wait forever
safely:{[cb;a] @[cb;a;{[cb;e] err e; @[cb;(0b;refusalof e);err]}[cb]];};
err:{[e] lg.ev[`error;`callback;enlist[`error]!enlist e];};

reply:{[id;a]
  / qsp's answer to async call id. An id no call is waiting for - one already failed, or sent by
  / something else - is ignored
  if[not id in key pending;:()];
  cb:pending id;
  forget id;
  safely[cb;a];
  };
fail:{[id;m] lg.ev[`warn;`qsp.failed;`id`reason!(id;m)]; cb:pending id; forget id; safely[cb;(0b;refusalof m)];};

/ fail every call waiting longer than t: a qsp that never answers must not hold its callers
expire:{[t] ids:where sentat<.z.p-t; fail[;"qsp did not answer in ",string t] each ids; :count ids;};

/ the refusal dictionary for a message signalled rather than returned as data
refusalof:{[m]
  m:$[10h=type m;m;-3!m];
  c:qsp.classify m;
  :`reason`rule`code`kind`subject!($["qsp: "~5#m;m;"qsp: ",m];`;c`code;c`kind;c`subject);
  };

/ ------------------------------------------------------------------ calling

call:{[b;op;args;cb;async]
  if[not op in key ops;'"agenticq: unknown backend op ",string op];
  msg:(ops op) args;
  if[not async;
    r:@[{(1b;connect[x] y)}[b];msg;{(0b;x)}];
    :cb $[r 0;r;(0b;refusalof r 1)]];
  h:@[connect;b;{(::)}];
  if[(::)~h;:cb (0b;refusalof "cannot reach the qsp process")];
  id:.z.m.nextid+:1;
  .z.m.pending[id]:cb; .z.m.waitingon[id]:h; .z.m.sentat[id]:.z.p;
  r:@[{neg[x] y;1b}[h];(`.qsp.async;id;msg);{0b}];
  if[not r;forget id;:cb (0b;refusalof "could not send to the qsp process")];
  };

/ call, waiting for the answer: (1b;value) or (0b;refusal)
out:();
callsync:{[b;op;args] .z.m.out:(); call[b;op;args;{[x] .z.m.out:enlist x};0b]; if[0=count out;'"agenticq: no answer from qsp"]; :first out;};

/ is message x from handle w qsp's reply to one of this module's calls, (`.qsp.reply;id;answer)?
isreply:{[w;x]
  if[not w in value handles;:0b];
  if[not (type x) in 0 11h;:0b];
  :(3=count x)and(first x)~`.qsp.reply;
  };
incoming:{[x] :reply[x 1;x 2];};

export:([new;call;callsync;reply;incoming;dropped;expire;isreply;refusalof]);
