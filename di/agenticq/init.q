/ di.agenticq - LLM agents asking questions of a qsp-policed kdb+ database
/   agq:use`di.agenticq
/   agq.init[([backend:([host:"qsp1";port:5100;login:`agenticq;pass:"..."]);store:"/var/agenticq";config:()!()])]
/   s:agq.open[`alice;`ipc;`]           / a session: a conversation, as one user
/   agq.ask[s;"what was NVDA's VWAP?"]   / a turn: one question
/   agq.plan[s;needs]                    / can it be answered from what alice can see?
/   agq.query[s;q;()!()]                 / run q as alice: the result and a receipt, or the refusal,
/                                        / with fixes qsp has already allowed
/   agq.check[s;answer;ids]              / is every number in the answer in a receipt?
/   agq.serve[]                          / answer IPC: q clients, admins and the edge service
/ agenticq points at a qsp server - whatever holds the data behind it - and holds no data itself.
/ qsp decides what each user may read; agenticq helps them get an answer within it. Everything
/ it produces goes back through qsp as the same user, so it can make an agent slower or less
/ helpful, but never let it read more. See docs/architecture.md

back:use`.backend;
store:use`.store;
fix:use`.fix;
work:use`.work;
chk:use`.check;
pln:use`.plan;
qry:use`.query;
learn:use`.learn;
ipc:use`.ipc;
mon:use`.monitor;
lg:use`.logs;
qsp:use`di.qsp;

version:first read0`:::VERSION;

/ ------------------------------------------------------------------ configuration

defaults:([
  rowcap:100;             / rows of a result sent back; the full count is said
  cellcap:20;             / items of a list in one cell sent back: a by query that selects a
                          / column without aggregating it puts every value of the group in a cell
  resultbytes:262144;     / most JSON bytes of a result sent back: rows are shed to fit, as a
                          / model provider refuses a request past a size, and the conversation
                          / carries every result
  monitorrows:10000;      / rows a monitor's query may return: it is evaluated on all of them
                          / every few seconds - more is a query to aggregate first
  keepcells:1000000;      / a session keeps results up to this many cells, for save
  keepresults:20;         / ...and at most this many, the newest
  sessionidle:0D02:00;    / an open session unused this long leaves memory; the store reopens it
  calltimeout:0D00:05;    / an asynchronous qsp call unanswered this long fails
  autofixclients:`symbol$(); / clients that may ask for fixes to be applied for them
  maxfixes:2;             / fixes applied to one query, at most
  alwaysfix:enlist`q.nyi; / fixes applied for every client: they change how q reads, not what
  workspaceroot:`;        / where users' workspaces are; ` for none
  workspacettl:0Wn;       / how long a saved file is kept
  checkmaxbytes:200000000; / largest saved result check will load
  minsessions:3;          / a candidate term must come from this many sessions...
  minusers:2;             / ...of this many users
  alertwindow:0D01:00;    / probe alerts look this far back
  alertnames:10;          / distinct hidden names refused in the window that raise an alert
  alertrefusals:20;       / refusals with no answer in the window that raise an alert
  retention:()!();        / store table -> timespan kept
  port:0Ni;               / the IPC port; 0N for the process's own
  public:0b;              / answer other machines (an edge elsewhere), not only this one
  gateways:`symbol$();    / IPC logins that may name users to agenticq
  pulseuser:`;
  edges:`symbol$();       / IPC logins of the edge service (edge/): they name the user, speak JSON,
                          / and are answered by deferred response, so a slow query blocks no one
  admins:`symbol$();      / IPC logins that may make the admin calls
  loglevel:`info]);       / trace, debug, info, warn, error or fatal

cfg:defaults;
b:(::);
inited:0b;

/ the primer agenticq adds to qsp's: its own method
primerfile:{[f] :hsym`$((1+last where f="/")#f),"primer.md";} first -3#value {x};

/ ------------------------------------------------------------------ sessions
/ id -> what a session holds while it is open: its user, client, model, the turn and its
/ question, the user's brief (cached for a minute), the results its queries returned (by receipt
/ id, for save), the refused queries it has sent (by hash, for repeat), and when it was last used.
/ All of it can be lost: a session idle for sessionidle, or open at a restart, is reopened from
/ the store, and what it no longer holds comes from qsp

sessions:(`guid$())!();

blank:{[u;client;model;t;q]
  :([user:u;client:client;model:model;turn:t;question:q;brief:(::);briefat:0Np;
    results:(`guid$())!();receipts:(`guid$())!();refused:(`guid$())!();folder:"";
    focusdates:`date$();lastdates:`date$();used:.z.p]);
  };

open:{[u;client;model]
  / a new session for user u, reached through client, answering with model
  chkinit[];
  if[not -11h=type u;'"agenticq: a user is a symbol"];
  s:first -1?0Ng;
  .z.m.sessions[s]:blank[u;client;model;0;""];
  store.add[`sessions;`id`user`client`model`opened!(s;u;client;model;.z.p)];
  :s;
  };

/ session s's state, reopened from the store if it is not open
sess:{[s]
  if[s in key sessions;.z.m.sessions[s;`used]:.z.p;:sessions s];
  r:store.fetch[`sessions;s];
  if[0=count r;'"agenticq: no session ",string s];
  / computed first: q-sql resolves a module's names in the caller's namespace
  ts:store.rows`turns;
  ts:select from ts where session=s;
  t:0^exec max turn from ts;
  .z.m.sessions[s]:blank[r`user;r`client;r`model;t;$[t>0;last exec question from ts where turn=t;""]];
  :sessions s;
  };

/ drop the sessions unused for sessionidle from memory
idle:{[] i:where cfg[`sessionidle]<.z.p-{x`used} each sessions; .z.m.sessions:i _ sessions; :count i;};
userof:{[s] :(sess s)`user;};

ask:{[s;q]
  / a new turn in session s: the question q, which every query until the next is asked for
  st:sess s;
  t:1+st`turn;
  .z.m.sessions[s;`turn]:t;
  .z.m.sessions[s;`question]:(),q;
  / a question that names its dates is the session's focus from now on: a follow-up that names
  / none drills into these, not into an earlier topic's
  if[count ds:pln.qdates (),q;.z.m.sessions[s;`focusdates]:ds;.z.m.sessions[s;`lastdates]:ds];
  store.add[`turns;`session`turn`user`question`asked!(s;t;st`user;(),q;.z.p)];
  :t;
  };

answered:{[s;a]
  / turn's answer a is given: recorded with the messages
  st:sess s;
  store.change[`turns;(s;st`turn);enlist[`answered]!enlist .z.p];
  store.add[`messages;`session`turn`role`content!(s;st`turn;`answer;(),a)];
  };

close:{[s]
  if[not s in key sessions;:()];
  store.change[`sessions;s;enlist[`closed]!enlist .z.p];
  .z.m.sessions:(enlist s) _ sessions;
  };

/ the context of session s's current turn, as qsp records it
ctxof:{[s]
  st:sess s;
  :`session`turn`question`model`client!(s;`long$st`turn;4000 sublist st`question;st`model;st`client);
  };

/ ------------------------------------------------------------------ continuations
/ Every operation is written once, with a continuation k called with its answer. Called from the
/ websocket, ax is 1b and each qsp call goes asynchronously: the process serves others while it
/ waits. Called from q, IPC or HTTP, ax is 0b, every continuation runs before the call returns,
/ and the sync wrapper below returns its answer

bk:{[op;args;ax;k] back.call[b;op;args;k;ax];};

/ run each of calls - (op;args) pairs - and continue with their answers, in order
gathers:(`long$())!();
gid:0;
alln:{[calls;ax;k]
  if[0=count calls;:k ()];
  g:.z.m.gid+:1;
  .z.m.gathers[g]:([n:count calls;got:(count calls)#enlist (::);left:count calls;k:k]);
  {[g;ax;i;c] bk[c 0;c 1;ax;{[g;i;r] gathered[g;i;r]}[g;i]]}[g;ax]'[til count calls;calls];
  };
gathered:{[g;i;r]
  if[not g in key gathers;:()];
  .z.m.gathers[g;`got;i]:r;
  .z.m.gathers[g;`left]-:1;
  if[0<gathers[g;`left];:()];
  x:gathers g;
  .z.m.gathers:(enlist g) _ gathers;
  x[`k] x`got;
  };

/ a continuation that has not run when the call returns is a fault: said, never answered with (::)
out:();
sync:{[f;args] .z.m.out:(); f . args,enlist {[x] .z.m.out:enlist x}; if[0=count out;'"agenticq: no answer from a synchronous call"]; :first out;};

/ ------------------------------------------------------------------ brief
/ the user's describe without the rules and whitelist, with the data's shape and agenticq's
/ primer version - cached for a minute per session: a query writer asks for it often

briefk:{[s;ax;k]
  st:sess s;
  if[not (::)~st`brief;if[0D00:01>.z.p-st`briefat;:k (1b;st`brief)]];
  bk[`brief;enlist[`u]!enlist st`user;ax;{[s;k;r] if[r 0;.z.m.sessions[s;`brief]:r 1;.z.m.sessions[s;`briefat]:.z.p]; k r}[s;k]];
  };
brief:{[s] :sync[briefk;(s;0b)];};

/ ------------------------------------------------------------------ plan

termsk:{[s;opts;ax;k]
  briefk[s;ax;{[opts;k;r] if[not r 0;:k r]; k (1b;pln.searchterms[r 1;opts])}[opts;k]];
  };
terms:{[s;opts] :sync[termsk;(s;opts;0b)];};

plank:{[s;needs;ax;k]
  st:sess s;
  store.add[`queries;`session`turn`user`text`status!(s;st`turn;st`user;.j.j needs;`plan)];
  briefk[s;ax;{[s;needs;ax;k;r]
    if[not r 0;:k (0b;r 1)];
    br:r 1;
    st:sess s;
    v:raze pln.verdicts[br;needs];
    tm:pln.termsfor[br;needs;ctxof[s]`question];
    bq:pln.basequery[br;needs];
    d:`verdicts`terms`estimate`answerable!(v;tm;(::);all v[`verdict] in `ok`filtered);
    if[(count st`focusdates)and not (st`focusdates)~st`lastdates;
      d[`scope]:`focusdates`lastdates`note!(st`focusdates;st`lastdates;
        "Session focus date was ",(", " sv string st`focusdates),"; previous query widened to ",(", " sv string st`lastdates),
        ". If this follow-up drills down without naming a new date range, default back to ",(", " sv string st`focusdates)," for the primary breakdown (and optionally note the wider window alongside).")];
    if[0=count bq;:k (1b;d)];
    bk[`estimate;`u`q!(userof s;bq);ax;{[d;bq;k;r] d[`estimate]:$[r 0;(enlist[`query]!enlist bq),r 1;(::)]; k (1b;d)}[d;bq;k]]}[s;needs;ax;k]];
  };
plan:{[s;needs] :sync[plank;(s;needs;0b)];};

/ ------------------------------------------------------------------ query

/ the fix candidates for refusal r of query q, as the user's brief and whitelist allow
fixcands:{[br;q;r] :fix.candidates[`brief`fns!(br;$[count known`fns;known`fns;qfns`defaults]);q;r];};

/ a query's hash, as a guid: what repeat looks a query up by. Never a symbol: a symbol made from
/ what a client sends is kept for the life of the process
hashof:{[q] :0x0 sv md5 q;};

/ ------------------------------------------------------------------ scripts
/ a query written as named steps, then what they make, one to a line or separated by ;
/   r1:select vwap:size wavg price by sym from trades where date=2026.10.08
/   r2:select bid:last bid by sym from quotes where date=2026.10.08
/   r1 lj r2
/ Every step is checked first, as qsp's validate checks a query - the rewrite, permissions and
/ partition limits, nothing evaluated - and the first refused is answered, naming its step and line,
/ before anything runs: a mistake in the last line costs milliseconds, not the work of the lines
/ before it. Then the last line runs once, each earlier step's name standing for its query in
/ parentheses: qsp polices every step again inside it. Run step by step, a ten-step script
/ evaluated its first step ten times. Only when that run fails as it is evaluated - q's own error,
/ a result too big - are the steps run one at a time, each as a query of its own, so the step that
/ fails says so by itself, with the steps before it that ran

/ a step named for a table or column would stand in for it; nor may one take one of q's own names:
/ a step sv turns every later "x sv y" into x (sv's query) y. () when the names are fine
scriptbad:{[br;sc]
  taken:(br[`tabs;`tbl]),raze br[`tabs;`columns];
  if[count c:sc[0] inter taken;:no[`script.name;`shape;"a step may not be named for a table or column: ",", " sv string c]];
  if[count c:sc[0] inter qry.qnames;:no[`script.name;`shape;"a step may not be named for a q keyword or function: ",(", " sv string c)," - rename it, e.g. ",string[first c],"1"]];
  / nor may a column take a step's name: each step's name in a later line stands for its query, so
  / q1:... inside a select becomes (select ...):... - not q
  if[count c:distinct raze {[ns;x] t:@[-4!;x;()]; i:where t~\:enlist ":"; ns inter `$t i-1}[sc[0] except `] each sc 1;
    :no[`script.name;`shape;"a column may not be named for a step: ",(", " sv string c)," is a step of this script - rename the column (or the step)"]];
  :();
  };

scriptk:{[s;sc;opts;ax;k]
  briefk[s;ax;{[s;sc;opts;ax;k;br]
    if[not br 0;:k br];
    if[count r:scriptbad[br 1;sc];:k r];
    bs:qry.expandall sc;
    cx:`s`sc`bs`opts`ax`k!(s;sc;bs;opts;ax;k);
    alln[{[s;x] (`validate;`u`q!(userof s;x))}[s] each bs;ax;checked cx]}[s;sc;opts;ax;k]];
  };
/ every step checked and allowed: the last line, the steps in it, run once. It fails as it is
/ evaluated - a runtime error or a limit - and the steps run one at a time to say which; any other
/ refusal is the last line's, nothing having run
once:{[cx;run]
  queryk[cx`s;last cx`bs;cx`opts;cx`ax;{[cx;run;r]
    if[not r 0;:cx[`k] r];
    o:r 1;
    sn:-1_cx[`sc;0];
    if[`ok=o`status;o[`steps]:{enlist[`step]!enlist x} each sn;:cx[`k] (1b;o)];
    if[o[`kind] in `runtime`limit;:run cx];
    n:last cx[`sc;0];
    o[`steps]:();
    o[`step]:$[null n;`final;n];
    o[`line]:count cx[`sc;0];
    o[`statement]:$[null n;"";string[n],":"],last cx[`sc;1];
    cx[`k] (1b;o)}[cx;run]];
  };
/ every step checked: run them, or answer the first refused. It is sent as a query, so its answer
/ is a refusal like any other, with the fixes qsp allows; refused before it is evaluated, it runs
/ nothing, and no fix is applied to it. A step validate refuses that runs after all (a check that
/ needed data it did not have) has run: the script runs from its first step, as it would have
checked:{[cx;vr]
  bad:where {$[x 0;not 1b~x[1;`allowed];0b]} each vr;
  run:{[cx] stepk `s`sc`i`d`done`opts`ax`k!(cx`s;cx`sc;0;(`symbol$())!();();cx`opts;cx`ax;cx`k)};
  if[0=count bad;:once[cx;run]];
  i:first bad; n:cx[`sc;0;i];
  queryk[cx`s;cx[`bs] i;(`autofix`save)_cx`opts;cx`ax;{[cx;run;i;n;r]
    if[not r 0;:cx[`k] r];
    o:r 1;
    if[`ok=o`status;:run cx];
    o[`steps]:();
    o[`step]:$[null n;`final;n];
    o[`line]:1+i;
    o[`statement]:$[null n;"";string[n],":"],cx[`sc;1;i];
    o[`checked]:"every step was checked before any ran: this is the first refused, and nothing ran";
    cx[`k] (1b;o)}[cx;run;i;n]];
  };
stepk:{[cx]
  i:cx`i; n:cx[`sc;0;i]; b:qry.expand[cx`d;cx[`sc;1;i]];
  fin:i=count[cx[`sc;0]]-1;
  queryk[cx`s;b;$[fin;cx`opts;(enlist`save)_cx`opts];cx`ax;{[cx;n;b;fin;r]
    if[not r 0;:cx[`k] r];
    o:r 1;
    if[not fin;o:(key[o] inter `status`rows`receipt`code`kind`reason`at`fixes`applied)#o];
    o[`steps]:cx`done;
    / a step that fails says which, the last line too: its name (final when it has none), its
    / number counting from 1, and the statement as it was written. The steps before it ran
    if[not `ok=o`status;
      o[`step]:$[null n;`final;n];
      o[`line]:1+cx`i;
      o[`statement]:$[null n;"";string[n],":"],cx[`sc;1;cx`i]];
    if[fin or not `ok=o`status;:cx[`k] (1b;o)];
    / an applied fix changed the step: later steps use what ran
    if[count a:o`applied;b:last[a]`to];
    cx[`d;n]:b;
    cx[`done],:enlist `step`rows`receipt!(n;o`rows;o[`receipt;`id]);
    cx[`i]+:1;
    stepk cx}[cx;n;b;fin]];
  };

/ ------------------------------------------------------------------ dry run
/ a query or script checked and sized, nothing run: every step validated, as a script's steps are
/ before they run, then - all allowed - estimated against the limits (rows and bytes read and
/ returned, a verdict: fits, large, toobig). The first refused step comes back as query's refusals
/ do, with the names it may have meant and the fixes qsp allows - each validated, none applied,
/ since nothing runs; in a script each fix also carries the whole script with that step replaced.
/ The gate a query writer passes before it runs anything: (1b;`ok`steps`refused!(...))
dryrunk:{[s;q;ax;k]
  if[not 10h=type q;:k (0b;back.refusalof "a query is a string of q-SQL")];
  briefk[s;ax;{[s;q;ax;k;br]
    if[not br 0;:k br];
    br:br 1;
    sc:qry.script q;
    one:0=count sc;
    if[one;sc:(enlist `;enlist q)];
    if[count r:scriptbad[br;sc];
      :k (1b;`ok`steps`refused!(0b;();(r 1),`status`step`line`statement`fixes`didyoumean`tableswith!(`refused;`final;0;"";();`symbol$();`symbol$())))];
    bs:qry.expandall sc;
    cx:`s`q`one`sc`bs`br`ax`k!(s;q;one;sc;bs;br;ax;k);
    alln[{[s;x] (`validate;`u`q!(userof s;x))}[s] each bs;ax;drychecked cx]}[s;q;ax;k]];
  };
dryrun:{[s;q] :sync[dryrunk;(s;q;0b)];};
drystep:{[cx;i] n:cx[`sc;0;i]; :`step`line`statement!($[null n;`final;n];1+i;$[null n;"";string[n],":"],cx[`sc;1;i]);};
drychecked:{[cx;vr]
  ok:{$[x 0;1b~x[1;`allowed];0b]} each vr;
  steps:{[cx;v;i] (drystep[cx;i]),`allowed`code`kind`reason!$[v 0;(1b~v[1;`allowed];v[1;`code];v[1;`kind];$[1b~v[1;`allowed];"";v[1;`reason]]);(0b;`error;`runtime;$[10h=type v 1;v 1;.Q.s1 v 1])]}[cx]'[vr;til count vr];
  if[not all ok;
    i:first where not ok; v:vr i;
    / a later step refused for the same reason only builds on this one: it is blocked, not wrong
    r0:steps[i;`reason];
    steps:{[i;r0;s;j] $[(j>i)and(not s`allowed)and r0~s`reason;s,`allowed`code`kind`reason!(0b;`blocked;`;"blocked: it uses a step refused above");s]}[i;r0]'[steps;til count steps];
    o:$[v 0;(`code`kind`subject`reason`rule#v 1),enlist[`status]!enlist `refused;`status`code`kind`subject`reason`rule!(`error;`error;`runtime;"";$[10h=type v 1;v 1;.Q.s1 v 1];`)];
    o,:drystep[cx;i];
    :dryfix[cx;steps;i;o]];
  alln[{[s;x] (`estimate;`u`q!(userof s;x))}[cx`s] each cx`bs;cx`ax;dryestimated[cx;steps]];
  };
/ the refused step's fixes: candidates as query's refusals get them, each validated as the user
dryfix:{[cx;steps;i;o]
  br:cx`br; b:cx[`bs] i;
  o[`didyoumean]:$[o[`code] in `columns.unknown`tables.unknown;qry.didyoumean[br;o`subject];`symbol$()];
  o[`tableswith]:$[o[`code]=`columns.unknown;qry.tableswith[br;o`subject];`symbol$()];
  o[`fixes]:();
  cs:@[fixcands[br;b];o;{([]code:`symbol$();what:();query:())}];
  done:{[cx;steps;o] cx[`k] (1b;`ok`steps`refused!(0b;steps;o))};
  if[0=count cs;:done[cx;steps;o]];
  alln[{[s;x] (`validate;`u`q!(userof s;x))}[cx`s] each cs`query;cx`ax;{[cx;steps;i;o;cs;done;vr]
    fx:cs where {$[x 0;1b~x[1;`allowed];0b]} each vr;
    / in a script, the fix stands in for the refused step, named as it was
    if[not cx`one;
      / (built outside q-sql: in an update, i is the row number, not this step's)
      sx:{[cx;j;f] ts:@[cx[`sc;1];j;:;f]; ";\n" sv {$[null x;y;string[x],":",y]}'[cx[`sc;0];ts]}[cx;i] each fx`query;
      fx:fx,'([]script:sx)];
    o[`fixes]:fx;
    done[cx;steps;o]}[cx;steps;i;o;cs;done]];
  };
dryestimated:{[cx;steps;er]
  est:{$[x 0;`verdict`rows`exact`bytes`advice!(x[1;`verdict];x[1;`result;`rows];x[1;`result;`exact];x[1;`result;`bytes];x[1;`advice]);`verdict`advice!(`unknown;enlist $[10h=type x 1;x 1;.Q.s1 x 1])]} each er;
  steps:{[s;e] s,enlist[`estimate]!enlist e}'[steps;est];
  big:`toobig=est@\:`verdict;
  :cx[`k] (1b;`ok`steps`refused!(not any big;steps;(::)));
  };

/ opts: autofix (1b to have fixes applied, for a client allowed it), save (a file name), and,
/ set by agenticq itself on a fix it applies, original and fixes
queryk:{[s;q;opts;ax;k]
  st:sess s;
  if[not 10h=type q;:k (0b;back.refusalof "a query is a string of q-SQL")];
  if[count sc:qry.script q;:scriptk[s;sc;opts;ax;k]];
  c:ctxof s;
  if[`original in key opts;c[`original]:opts`original;c[`fixes]:opts`fixes];
  bk[`runr;`u`q`ctx!(st`user;q;c);ax;{[s;q;opts;ax;k;r] ran[s;q;opts;ax;k;r]}[s;q;opts;ax;k]];
  };

ran:{[s;q;opts;ax;k;r]
  st:sess s;
  d:$[r 0;r 1;(`status`result`rewritten`receipt!(`error;(::);"";(::))),r 1];
  if[not `code in key d;d:d,`code`kind`subject`reason`rule!(`;`;"";"";`)];
  rid:$[99h=type d`receipt;d[`receipt;`id];0Ng];
  / the query's row in the store, added once what came back is known
  qr:`session`turn`user`text`hash`status`code`kind`subject`receipt`nfix`fixof`fixes!(
    s;st`turn;st`user;q;string hashof q;d`status;d`code;d`kind;d`subject;rid;$[`nfix in key opts;opts`nfix;0];
    $[`original in key opts;opts`original;""];$[`fixes in key opts;" " sv string opts`fixes;""]);
  if[`ok=d`status;store.add[`queries;qr]];
  if[`ok=d`status;
    v:d`result;
    if[not null rid;
      .z.m.sessions[s;`receipts;rid]:d`receipt;
      if[cfg[`keepcells]>=qry.cellsof v;
        .z.m.sessions[s;`results;rid]:v;
        if[cfg[`keepresults]<count sessions[s;`results];.z.m.sessions[s;`results]:(neg cfg`keepresults)#sessions[s;`results]]]];
    ds:pln.qdates q;
    if[count ds;
      if[0=count sessions[s;`focusdates];.z.m.sessions[s;`focusdates]:ds];
      .z.m.sessions[s;`lastdates]:ds];
    sh:qry.shape[cfg;v];
    o:(`status`rewritten`receipt#d),sh;
    o[`applied]:$[`applied in key opts;opts`applied;()];
    ns:qry.lintresult[cfg;q;v;sh];
    / scope-drift nudge: if session started on a single focus date and a follow-up with no explicit dates queries a multi-day range
    if[(st[`turn]>2)and(1=count sessions[s;`focusdates])and 1<count ds;
      if[0=count pln.qdates ctxof[s]`question;
        ns,:enlist "Scope note: session focus date was ",string[first sessions[s;`focusdates]],
          ", but this query ran over ",(", " sv string ds)," while the question named no dates - if drilling into the original focus, report ",
          string[first sessions[s;`focusdates]]," as the primary breakdown."]];
    if[count ns;o[`notes]:ns];
    if[not `save in key opts;:k (1b;o)];
    :savek[s;rid;opts`save;$[`formats in key opts;opts`formats;`symbol$()];ax;{[o;k;r] o[`file]:$[r 0;r 1;r[1;`reason]]; k (1b;o)}[o;k]]];
  / refused: what the agent can do next
  h:hashof q;
  rep:$[h in key st`refused;st[`refused] h;(::)];
  .z.m.sessions[s;`refused;h]:`time`code!(.z.p;d`code);
  o:(`status`rewritten`code`kind`subject`reason`rule#d),`fixes`didyoumean`tableswith`repeat`applied!(();`symbol$();`symbol$();rep;$[`applied in key opts;opts`applied;()]);
  / q's own error names no place: qsp finds the part that fails alone, where the data is
  if[(`runtime=d`kind)and not d[`code] in `q.stop`q.wsfull`q.nyi;
    :bk[`locate;`u`q!(st`user;q);ax;{[s;q;opts;ax;k;o;qr;r] if[r 0;if[count r 1;o[`at]:r 1]]; refusedk[s;q;opts;ax;k;o;qr]}[s;q;opts;ax;k;o;qr]]];
  refusedk[s;q;opts;ax;k;o;qr];
  };

/ a refusal, with what the agent can do next: names it may have meant, and the fixes qsp allows
refusedk:{[s;q;opts;ax;k;o;qr]
  briefk[s;ax;{[s;q;opts;ax;k;o;qr;br]
    if[not br 0;store.add[`queries;qr];:k (1b;o)];
    br:br 1;
    if[o[`code] in `columns.unknown`tables.unknown;o[`didyoumean]:qry.didyoumean[br;o`subject]];
    if[o[`code]=`columns.unknown;o[`tableswith]:qry.tableswith[br;o`subject]];
    cs:@[fixcands[br;q];o;{([]code:`symbol$();what:();query:())}];
    if[0=count cs;store.add[`queries;qr];:k (1b;o)];
    / validated as the user: only fixes qsp allows are offered. The continuation's context is one
    / dictionary - a q function takes at most eight arguments
    cx:`s`q`opts`ax`k`o`qr`cs!(s;q;opts;ax;k;o;qr;cs);
    alln[{[s;x] (`validate;`u`q!(userof s;x))}[s] each cs`query;ax;fixed[cx]]}[s;q;opts;ax;k;o;qr]];
  };

/ the fixes qsp allowed, offered; or, for a client allowed it, the first applied
fixed:{[cx;vr]
  s:cx`s; q:cx`q; opts:cx`opts; ax:cx`ax; k:cx`k; o:cx`o; qr:cx`qr; cs:cx`cs;
  ok:{[v] $[v 0;v[1;`allowed];0b]} each vr;
  fx:cs where ok;
  o[`fixes]:fx;
  store.add[`queries;qr,`offered`offer1!(count fx;$[count fx;fx[0;`query];""])];
  n:$[`nfix in key opts;opts`nfix;0];
  st:sess s;
  can:((1b~opts`autofix)and (st`client) in cfg`autofixclients)or all (fx`code) in cfg`alwaysfix;
  / applied only when qsp allowed exactly one: two allowed fixes are two readings of the query,
  / and which was meant is the writer's to say
  if[not can and (1=count fx) and n<cfg`maxfixes;:k (1b;o)];
  f:first fx;
  o2:`autofix`nfix`original`fixes`applied!(1b;n+1;$[`original in key opts;opts`original;q];
    ($[`fixes in key opts;opts`fixes;`symbol$()]),f`code;
    ($[`applied in key opts;opts`applied;()]),enlist `code`what`from`to!(f`code;f`what;q;f`query));
  if[`save in key opts;o2[`save]:opts`save;o2[`formats]:$[`formats in key opts;opts`formats;`symbol$()]];
  queryk[s;f`query;o2;ax;k];
  };

/ agenticq's own refusal, as qsp's are given: (0b;reason, rule, code, kind, subject)
no:{[code;kind;m] :(0b;`reason`rule`code`kind`subject!("agenticq: ",m;`;code;kind;""));};

/ ------------------------------------------------------------------ workspaces

wroot:{[] :cfg`workspaceroot;};

/ save the result with receipt rid as name, in the session's folder: if the policy lets the user
/ export (qsp's exportgroup), and the result is still to hand - kept by the session, or by qsp's
/ receipt - or can be run again
savek:{[s;rid;name;fmts;ax;k]
  if[10h<>type name;name:string name];
  if[-11h=type fmts;fmts:enlist fmts];
  fmts:`symbol$fmts;
  if[10h=type rid;rid:"G"$rid];
  briefk[s;ax;{[s;rid;name;fmts;ax;k;br]
    if[not br 0;:k br];
    if[not br[1;`export];:k no[`export.denied;`permission;"this user may not save results out of the database - the policy's exportgroup decides who may"]];
    st:sess s;
    / the result and its receipt: the session's, or qsp's
    if[rid in key st`results;:k wrote[s;rid;name;fmts;st[`results] rid;st[`receipts] rid]];
    bk[`receipt;`u`id!(st`user;rid);ax;{[s;rid;name;fmts;ax;k;r]
      if[not r 0;:k r];
      rc:r[1;`receipt];
      if[not (rc`user)~userof s;:k no[`receipt.unknown;`permission;"no receipt ",string[rid]," that this login may read"]];
      if[not (::)~r[1;`values];:k wrote[s;rid;name;fmts;r[1;`values];rc]];
      / too big for qsp to have kept: run its query again, and save that, with its own receipt
      queryk[s;rc`query;`save`formats!(name;fmts);ax;{[k;r] k $[r 0;$[`file in key r 1;(1b;r[1;`file]);(0b;r 1)];r]}[k]]}[s;rid;name;fmts;ax;k]]}[s;rid;name;fmts;ax;k]];
  };

wrote:{[s;rid;name;fmts;v;rc]
  st:sess s;
  r:@[{[s;st;name;fmts;v;rc] work.write[wroot[];st`user;st`folder;name;v;rc;fmts]}[s;st;name;fmts;v];rc;{no[`workspace.refused;`shape;$["agenticq: "~10#x;10_x;x]]}];
  if[(2=count r)and 0b~first r;:r];
  {[s;st;rid;f] store.add[`files;`session`user`action`path`receipt!(s;st`user;`save;f;rid)]}[s;st;rid] each r;
  :(1b;`files`receipt!(r;rid));
  };
saveresult:{[s;rid;name;fmts] :sync[savek;(s;rid;name;fmts;0b)];};

folder:{[s;f]
  / the folder in the user's workspace that session s saves into from now on
  st:sess s;
  work.list[wroot[];st`user;f];
  .z.m.sessions[s;`folder]:f;
  :f;
  };
files:{[s;f]
  st:sess s;
  r:work.list[wroot[];st`user;$[(::)~f;st`folder;f]];
  :r;
  };
read:{[s;path;n]
  / the first n rows of a saved result, its row count and its columns' types
  st:sess s;
  v:work.load1[wroot[];st`user;path];
  store.add[`files;`session`user`action`path!(s;st`user;`read;path)];
  :qry.shape[cfg;$[n>0;n sublist v;v]],`rows`receipt!(count v;work.receipttext[wroot[];st`user;path]);
  };
remove:{[s;path]
  st:sess s;
  r:work.remove[wroot[];st`user;path];
  store.add[`files;`session`user`action`path!(s;st`user;`delete;path)];
  :r;
  };

/ ------------------------------------------------------------------ receipts

/ receipt id, as qsp keeps it - to the user it ran as - with whether qsp vouches for it: signed by
/ a key it holds, and unchanged since
receiptk:{[s;id;ax;k]
  if[10h=type id;id:"G"$id];
  if[null id;:k no[`receipt.unknown;`shape;"a receipt id is a guid"]];
  u:userof s;
  bk[`receipt;`u`id!(u;id);ax;{[u;id;ax;k;r]
    if[not r 0;:k r];
    rc:r[1;`receipt];
    / in remote mode qsp grants the gateway every receipt it issued: hold the per-user line here
    if[not (rc`user)~u;:k no[`receipt.unknown;`permission;"no receipt ",string[id]," that this login may read"]];
    bk[`verify;enlist[`receipt]!enlist rc;ax;{[rc;v;k;x]
      ok:$[x 0;$[99h=type x 1;x[1;`valid];1b~x 1];0b];
      k (1b;`receipt`verified`kept!(rc;ok;not (::)~v))}[rc;r[1;`values];k]]}[u;id;ax;k]];
  };
receipt:{[s;id] :sync[receiptk;(s;id;0b)];};

/ ------------------------------------------------------------------ check

/ the values of each receipt an answer cites, then the verdict on each number in it
checkk:{[s;answer;ids;ax;k]
  st:sess s;
  ids:{$[-2h=type x;x;"G"$x]} each (),ids;
  have:ids where ids in key st`results;
  need:ids except have;
  alln[{[u;id] (`receipt;`u`id!(u;id))}[st`user] each need;ax;{[s;answer;ids;have;need;k;rs]
    st:sess s;
    vals:have!chk.valuesof each st[`results] have;
    / qsp's kept values, or a saved copy whose hash matches the receipt
    got:{[s;u;id;r]
      if[not r 0;:(::)];
      if[not (r[1;`receipt;`user])~u;:(::)];
      if[not (::)~r[1;`values];:chk.valuesof r[1;`values]];
      :savedvalues[s;id;r[1;`receipt]]}[s;st`user]'[need;rs];
    ok:not (::)~/:got;
    vals,:(need where ok)!got where ok;
    v:chk.verdicts[chk.numbers answer;vals];
    {[s;t;x] store.add[`checks;`session`turn`text`verdict`receipt`val!(s;t;x`text;x`verdict;x`receipt;x`val)]}[s;st`turn] each v;
    :k (1b;`numbers`summary`unread!(v;chk.summary v;ids except key vals))}[s;answer;ids;have;need;k]];
  };

/ the values of the copy of receipt rc's result saved in the user's workspace, if its hash
/ matches the receipt's
savedvalues:{[s;id;rc]
  st:sess s;
  f:store.rows`files;
  p:exec last path from f where receipt=id,action=`save,path like "*.qdat";
  if[0=count p;:(::)];
  / larger than checkmaxbytes: not loaded, and its numbers are unread
  n:@[{[u;p] work.size1[wroot[];u;p]}[st`user];p;{0N}];
  if[(null n)or n>cfg`checkmaxbytes;:(::)];
  r:@[{[u;p] work.load1[wroot[];u;p]}[st`user];p;{(::)}];
  if[(::)~r;:(::)];
  if[not (raze string -33!-8!r)~rc`resulthash;:(::)];
  :chk.valuesof r;
  };
check:{[s;answer;ids] :sync[checkk;(s;answer;ids;0b)];};

/ ------------------------------------------------------------------ for admins
/ never reachable from an agent's login, over any transport

suggestions:{[]
  / candidate terms, as terms.csv rows with the evidence for each: for qsp's admin UI to import
  :learn.candidates[store.rows`turns;store.rows`queries;cfg];
  };

alerts:{[]
  / probing patterns in the alert window, recorded as alerts the first time each is seen
  a:learn.alerts[store.rows`queries;cfg;.z.p];
  old:store.rows`alerts;
  new:a where not (`user`signal#a) in `user`signal#old;
  {[x] store.add[`alerts;x]} each new;
  :a;
  };

metrics:{[by]
  / how agents did, per model, client or user (by), or overall (`)
  if[not by in ``model`client`user;'"agenticq: metrics are by `model, `client, `user, or ` for all"];
  :learn.metrics[store.rows`sessions;store.rows`turns;store.rows`queries;store.rows`checks;by];
  };

purge:{[]
  / delete workspace files past workspacettl
  :work.purge[wroot[];cfg`workspacettl];
  };

query:{[s;q;opts] :sync[queryk;(s;q;opts;0b)];};

/ ------------------------------------------------------------------ the rest of the user's calls

termk:{[s;n;a;opts;ax;k]
  bk[`term;`u`term`args!(userof s;$[10h=type n;`$n;n];a);ax;{[s;opts;ax;k;r]
    if[not r 0;:k (0b;r 1)];
    queryk[s;r 1;opts;ax;k]}[s;opts;ax;k]];
  };
term:{[s;n;a;opts] :sync[termk;(s;n;a;opts;0b)];};

passk:{[op;s;q;ax;k] bk[op;`u`q!(userof s;q);ax;k];};
validate:{[s;q] :sync[passk;(`validate;s;q;0b)];};
estimate:{[s;q] :sync[passk;(`estimate;s;q;0b)];};
explain:{[s;q] :sync[passk;(`explain;s;q;0b)];};
rules:{[s] :sync[{[s;ax;k] bk[`rules;()!();ax;k]};(s;0b)];};
history:{[s;n] :sync[{[s;n;ax;k] bk[`history;`u`n!(userof s;n);ax;k]};(s;n;0b)];};

/ agenticq's primer: qsp's, and agenticq's method after it
primer:{[] :"\n" sv read0 primerfile;};

/ ------------------------------------------------------------------ for the transports

/ ------------------------------------------------------------------ what qsp says of itself
/ the policy's users and gateway logins (who may log in), its function whitelist (to write a fix
/ as text), its primer, and whether it answers: read at init, then again on the timer, each
/ asynchronously - agenticq never waits on a qsp that is busy with someone's query

known:([users:`symbol$();fns:()!();qspprimer:"";up:0b;qspversion:"";seen:0Np]);
learnt:{[k;f;r] if[r 0;.z.m.known[k]:f r 1]; if[k~`qspversion;.z.m.known[`up]:r 0;if[r 0;.z.m.known[`seen]:.z.p]];};
asks:(
  (`users;`users;{x`users});
  (`functions;`fns;{ns:(),x`functions; v:{@[qfns.resolve;x;{(::)}]} each ns; k:where not (::)~/:v; ns[k]!v k});
  (`primer;`qspprimer;{x});
  (`version;`qspversion;{x}));
qfns:use`di.qsp.core.fns;
refresh:{[ax] {[ax;x] bk[x 0;()!();ax;learnt[x 1;x 2]]}[ax] each asks;};

/ the primer an agent is given: agenticq's method, then qsp's on writing q it accepts
fullprimer:{[] :primer[],$[count known`qspprimer;"\n\n",known`qspprimer;""];};
primerversion:{[] :raze string md5 fullprimer[];};

/ a user's sessions, newest first, for the browser's list of chats
sessionsof:{[u]
  sr:store.rows`sessions;
  / a chat the user closed stays in the store, out of the list
  :`opened xdesc select id,title,model,client,opened,closed from sr where user=u,null closed;
  };

/ the roles of a conversation's messages, as a model takes them. A turn's recorded answer (answered)
/ and a person's rating (feedback) are kept in messages too, under roles of their own. A role a
/ client sends that is none of these is kept as other: never made a symbol from what it sent
chatroles:`user`assistant`tool`system;
roleof:{[x]
  r:$[99h=type x;$[`role in key x;x`role;""];""];
  r:$[-11h=type r;string r;10h=type r;r;""];
  :$[any r~/:string chatroles;chatroles (string chatroles)?r;`other];
  };

/ the conversation kept for session s, as its client sent it
messagesof:{[s]
  m:store.rows`messages;
  / a local: q-sql resolves a module's names in the caller's namespace
  cr:chatroles;
  :{@[.j.k;x;{x}]} each exec content from m where session=s,role in cr;
  };

savemessages:{[s;title;ms]
  / keep the conversation of session s - the messages not kept already - and its title
  st:sess s;
  m:store.rows`messages;
  cr:chatroles;
  n:count select from m where session=s,role in cr;
  ms:$[98h=type ms;ms;(),ms];
  new:n _ ms;
  {[s;t;x] store.add[`messages;`session`turn`role`content!(s;t;roleof x;.j.j x)]}[s;st`turn] each new;
  if[count title;store.change[`sessions;s;enlist[`title]!enlist title]];
  :count new;
  };

usage:{[s;u;m;i;o;ms] store.add[`usage;`session`user`model`tokensin`tokensout`ms!(s;u;m;i;o;ms)];};
/ the model tokens user u has used in the last day
spent:{[u] x:store.rows`usage; :exec sum tokensin+tokensout from x where user=u,time>.z.p-1D;};

/ the timer's work: idle sessions out of memory, qsp calls unanswered too long failed, and what
/ qsp says of itself asked again
/ Keep subscriptions independent of chat sessions. The same user goes to qsp every time.
/ A monitor is evaluated on its whole result - the latest minute of a day by minute is row 390,
/ past the rowcap a result sent back is cut to - up to monitorrows rows. What is sent to the page
/ is cut to rowcap as any result is: its first rows (head) or, for a time series, its last (tail)
monrun:{[u;q;k]
  bk[`runr;`u`q`ctx!(u;q;(::));1b;{[k;r]
    if[not first r;:k (0b;"Query refused or unavailable. Check permissions and resume.")];
    d:last r;
    w:$[`reason in key d;d`reason;""];
    if[not (`ok~d`status)and 99h=type d`receipt;:k (0b;$[(10h=type w)and count w;"Refused: ",w;"Query refused or unavailable. Check permissions and resume."])];
    v:d`result;
    t:$[99h=type v;$[98h=type key v;0!v;v];v];
    if[(98h=type t)and cfg[`monitorrows]<count t;
      :k (0b;"Result too large to monitor: ",string[count t]," rows, over ",string[cfg`monitorrows],". Aggregate it further - fewer buckets, symbols or days")];
    sh:qry.shape[cfg;v];
    tl:sh;
    if[(98h=type t)and cfg[`rowcap]<count t;
      tl:qry.shape[cfg;(neg cfg`rowcap)#t];
      tl[`rows]:count t;tl[`truncated]:1b];
    k (1b;`full`head`tail`receipt!(t;sh;tl;d`receipt))}[k]];
  };
nextMaintenance:0Np;
tick:{[]
  if[(null nextMaintenance)or .z.p>=nextMaintenance;
    .z.m.nextMaintenance:.z.p+0D00:00:10;
    idle[];back.expire cfg`calltimeout;refresh 1b];
  mon.tick monrun;
  };

/ a person's rating of an answer, kept with the chat
feedback:{[s;a] st:sess s; store.add[`messages;`session`turn`role`content!(s;st`turn;`feedback;.j.j a)]; :1b;};

/ a file from user u's own workspace, for download
download:{[u;p]
  r:work.bytes[wroot[];u;p];
  store.add[`files;`user`action`path!(u;`download;p)];
  :(1b;r);
  };

/ the policy's users and gateway logins: who may log in over IPC
users:{[] :known`users;};

/ for a load balancer's probe: whether qsp answered when last asked, within three timer ticks
health:{[]
  ok:(known`up)and(not null known`seen)and .z.p<(known`seen)+0D00:00:30;
  :`ok`version`qsp`qspseen`sessions!(ok;version;$[count known`qspversion;known`qspversion;"no answer"];known`seen;count sessions);
  };


serve:{[]
  / answer IPC on this process's port (or cfg port): q clients, admins and the edge service
  chkinit[];
  if[not null cfg`port;@[system;"p ",string cfg`port;{[p;e] '"agenticq: cannot listen on port ",string[p]," (",e,") - is another process on it?"}cfg`port]];
  if[0=system"p";'"agenticq: no port - start q with -p, or set port"];
  f:`open`ask`answered`close`briefk`brief`plank`termsk`queryk`termk`savek`folder`files`read`remove`checkk`passk`rules`history,
    `dryrunk`fullprimer`primer`primerversion`sessionsof`messagesof`savemessages`userof`version`usage`spent`feedback`download`users,
    `suggestions`alerts`metrics`purge`receiptk`tick`health;
  F:f!(open;ask;answered;close;briefk;brief;plank;termsk;queryk;termk;savek;folder;files;read;remove;checkk;passk;rules;history;
    dryrunk;fullprimer;primer;primerversion;sessionsof;messagesof;savemessages;userof;version;usage;spent;feedback;download;users;
    suggestions;alerts;metrics;purge;receiptk;tick;health);
  F[`monrun]:monrun;
  F,:`isreply`incoming`dropped!(back.isreply;back.incoming;back.dropped);
  ipc.install[F;cfg];
  / every second, for the monitors; a host's own .z.ts still runs at its own interval (ipc.tick)
  if[(0=system"t")or 1000<system"t";system"t 1000"];
  :system"p";
  };

/ ------------------------------------------------------------------ init

chkinit:{[] if[not inited;'"agenticq: call init first"];};

init:{[d]
  / d: backend (the qsp server - see backend/init.q), store (a directory), config
  / (settings that differ from defaults). Every one is required: an agent's tooling that
  / starts without somewhere to keep its sessions has nowhere to answer from
  if[not 99h=type d;'"agenticq: init takes a dictionary: backend, store, config"];
  if[count m:`backend`store except key d;'"agenticq: init needs ",", " sv string m];
  c:$[`config in key d;d`config;()!()];
  if[count bad:(key c) except key defaults;'"agenticq: unknown setting: ",", " sv string bad];
  x:defaults,c;
  .z.m.cfg:x;
  lg.setlvl cfg`loglevel;
  / the qsp agenticq loaded, whatever the backend: its fixes, codes and rendering are qsp's
  if[0>vercmp[qsp.version;"0.4.0"];'"agenticq: needs di.qsp 0.4.0 or later, and loaded ",qsp.version," from ",.Q.m.mp`di.qsp];
  .z.m.b:back.new d`backend;
  v:back.callsync[b;`version;()!()];
  if[not v 0;'"agenticq: cannot reach qsp: ",v[1;`reason]];
  / a qsp before 0.4.0 has no receipts, context or async replies
  if[0>vercmp[v 1;"0.4.0"];'"agenticq: needs qsp 0.4.0 or later, and the server has ",v 1];
  refresh 0b;
  if[not count known`users;'"agenticq: qsp would not list its users: is ",string[b`login]," one of the policy's gateway logins?"];
  store.open[`$(),d`store;cfg`retention];
  mon.restore `$(),d`store;
  .z.m.sessions:(`guid$())!();
  .z.m.inited:1b;
  :version;
  };

/ -1, 0 or 1 as version string a is before, the same as, or after b
vercmp:{[a;b] x:"J"$"." vs a; y:"J"$"." vs b; d:signum x-y; :$[count i:where d<>0;d first i;0];};

/ the settings in force, and the sessions open: functions, so a caller sees them as they are now
config:{[] :cfg;};
/ a store table, for admins and tests
storerows:{[t] :store.rows t;};
opensessions:{[] :key sessions;};

export:([init;open;ask;answered;close;plan;terms;query;term;validate;estimate;explain;rules;history;brief;primer;
  saveresult;folder;files;read;remove;check;receipt;suggestions;alerts;metrics;purge;serve;fullprimer;
  plank;termsk;queryk;termk;briefk;passk;savek;checkk;userof;sess;idle;version;config;opensessions;storerows;health;
  dryrun;dryrunk]);
