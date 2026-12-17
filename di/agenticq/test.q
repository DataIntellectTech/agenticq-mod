/ fixtures for test.csv: qsp servers on qsp's equities example, agenticq pointed at them, and helpers
/ agenticq holds no data: every test goes through a qsp server (di/qsp/bin/serve.q), as agenticq
/ always does. Three are started, as the tests need qsp configured three ways:
/   .t.q1   quant may save results (exportgroup)
/   .t.q2   ...and a receipt keeps no values (receiptcells 1), so check reads a saved copy
/   .t.q3   a scan of every partition is refused (requirepartition)
/ The example's database is built once in $TMPDIR/agenticq-test-db and reused, and loaded here too,
/ with the policy in .t.P: the oracle the tests compare agenticq's answers with. The store, the
/ workspaces and the servers' logs are made new in $TMPDIR/agenticq-test-<pid> and removed at the end

.t.tmp:$[count t:getenv`TMPDIR;t;"/tmp"];
.t.dir:.t.tmp,"/agenticq-test-",string .z.i;
system"rm -rf ",.t.dir;
system"mkdir -p ",.t.dir;

/ the equities example: its database and policy, as the oracle
.t.eqdir:.Q.m.mp[`di.qsp],"/examples/equities/";
system"l ",.t.eqdir,"mkhdb.q";
.t.db:.t.tmp,"/agenticq-test-db";
if[()~key hsym`$.t.db;mkhdb[.t.db;5]];
system"l ",.t.db;
system"l ",.t.eqdir,"policy/defs.q";
.t.P:qsp.fromfiles .t.eqdir,"policy";

/ a global function named like a column an agent might write: what shadows an alias, on the qsp
/ servers (-load) and here
px:{[x] x};
(hsym`$.t.dir,"/px.q") 0: enlist "px:{[x] x}";

/ ------------------------------------------------------------------ the qsp servers

/ every login, password x: the policy's users, agenticq's gateway login (agq), the edge's, an admin
.t.users:.t.dir,"/users.txt";
(hsym`$.t.users) 0: {x,":x"} each string (exec distinct user from qsp.access[.t.P;`]),`agq`gateway`edge`admin;
.t.port:20000+.z.i mod 20000;
.t.pids:();
/ wait until something answers on port p, up to s seconds
.t.up:{[p] :@[{hclose hopen `$"::",string[x],":agq:x";1b};p;0b];};
.t.wait:{[p;s] t:.z.p+s*0D00:00:01; while[(.z.p<t)and not .t.up p;system"sleep 0.2"]; :.t.up p;};
/ start a qsp server on port p with options a, and wait for it
.t.qsp:{[p;a]
  c:"timeout 600 q ",.Q.m.mp[`di.qsp],"/bin/serve.q -p ",string[p]," -U ",.t.users," -db ",.t.db," -policy ",.t.eqdir,"policy -load ",.t.dir,"/px.q -gateway agq ",a;
  .t.pids,:enlist first system c," -q </dev/null >>",.t.dir,"/qsp-",string[p],".log 2>&1 & echo $!";
  if[not .t.wait[p;60];'"qsp did not start on ",string[p],": see ",.t.dir,"/qsp-",string[p],".log"];
  :p;
  };
.t.q1:.t.qsp[.t.port+20;"-export quant"];
.t.q2:.t.qsp[.t.port+21;"-export quant -config receiptcells=1"];
.t.q3:.t.qsp[.t.port+22;"-export quant -config requirepartition=1b"];
/ a handle to a qsp server as a user of its policy: compliance reads its audit log
.t.qh:{[p;u] :hopen `$"::",string[p],":",string[u],":x";};

/ ------------------------------------------------------------------ helpers

.t.eq:{[a;b]
  if[a~b;:1b];
  -1"  expected: ",.Q.s1 b;
  -1"  got:      ",.Q.s1 a;
  :0b;
  };

.t.err:{[f;m]
  / evaluating f signals, with a message matching pattern m
  r:@[{(0b;value x)};f;{(1b;x)}];
  if[not r 0;-1"  ran and returned: ",.Q.s1 r 1;:0b];
  if[not r[1] like m;-1"  wrong message: ",r 1;:0b];
  :1b;
  };

/ the data of an answer (1b;data), or what refused it
.t.ok:{[r] if[not r 0;-1"  refused: ",.Q.s1 r 1;'"refused"]; :r 1;};

/ a refused query's dictionary: its status must be refused
.t.refused:{[r] d:.t.ok r; if[not `refused~d`status;-1"  status: ",.Q.s1 d`status;'"not refused"]; :d;};

/ a store table, read at the root: q-sql over a module's table is clearest here
.t.rows:{[t] :agq.storerows t;};

/ the backend for qsp server p
.t.bk:{[p] :([host:"localhost";port:p;login:`agq;pass:"x"]);};

/ an agenticq pointed at qsp server p, with config c, in a fresh store
.t.initq:{[p;c]
  d:.t.dir,"/store",string .t.n+:1;
  :agq.init[`backend`store`config!(.t.bk p;d;([workspaceroot:hsym`$.t.dir,"/ws"]),c)];
  };
.t.init:{[c] :.t.initq[.t.q1;c];};
.t.n:0;
