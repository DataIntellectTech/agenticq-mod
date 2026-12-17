/ di.agenticq.ipc - agenticq's calls over kdb IPC: q clients, admins, and the edge service
/   install[f;cfg]   take over the process's message handlers; f is agenticq's calls
/ agenticq answers IPC only. The browser chat, MCP, the JSON api, the agent and the models are the edge
/ service's (edge/, Python), which reaches agenticq here as one of the edges logins:
/   (`.agenticq.edge;op;user;payload)   the edge, naming the user it signed in (below)
/   (`.agenticq;call;args)              q: a policy user is themselves; a gateway login may name
/                                       the user in args; an admin login may make the admin calls
/ Who a request is from is never an argument a user gives: the login, checked by -u/-U or a .z.pw
/ installed before agenticq. Every call that names a session is refused unless the session is the
/ caller's own. It answers this machine only unless public is set. HTTP and websockets are refused

api:use`di.qsp.api;
lg:use`..logs;
mon:use`..monitor;

/ ------------------------------------------------------------------ state

F:(::);          / agenticq's calls, lent by install
C:()!();         / agenticq's configuration
before:()!();    / the handlers as they were

json:{[x] :api.encode[`json;x];};
loopback:2130706433i;
addr:{[] :"." sv string "i"$0x0 vs .z.a;};

/ ------------------------------------------------------------------ the calls
/ name -> (needs a session; the function). A function takes (user;args;ax;k) and answers k with
/ (1b;data) or (0b;refusal or message). args arrive from JSON or q: read here into q types

sid:{[a] s:a`session; :$[-2h=type s;s;10h=type s;"G"$s;0Ng];};
str:{[x] :$[10h=type x;x;-11h=type x;string x;-3!x];};
syms:{[x] :$[11h=type x;x;-11h=type x;enlist x;10h=type x;enlist `$x;`$str each x];};
/ the save formats asked for: only those there are, so nothing a client sends becomes a symbol
formats:`qdat`csv`json`parquet;
fmts:{[x] s:$[10h=type x;enlist x;-11h=type x;enlist string x;11h=type x;string x;str each (),x]; :formats (string formats)?s where s in string formats;};

/ a plan's needs from JSON: tables {t:[cols]} or [t], dates "d" or [d0,d1], syms [s]. Models send
/ these in more shapes than the schema asks for - dates keyed by table, a column list as one
/ string, ISO dates, empty or null values - so each is read as kindly as it can be, and what
/ cannot be read is said
/ JSON null parses as 0n in q; treat both (::) and 0n as empty
isempty:{[x] :$[(::)~x;1b;-9h=type x;null x;0b];};
parsedate:{[x]
  if[-14h=type x;:x];
  s:trim str x;
  if[0=count s;:0Nd];
  / ISO YYYY-MM-DD -> YYYY.MM.DD
  if[(10=count s)and(s[4]="-")and s[7]="-";s:@[s;4 7;:;"."]];
  :"D"$s;
  };
splitdates:{[x]
  if[isempty x;:()];
  if[-14h=type x;:enlist x];
  if[14h=type x;:x];
  if[10h=type x;
    s:trim x;
    if[0=count s;:()];
    / "2026.10.05..2026.10.08", "2026.10.05 to 2026.10.08", "2026.10.05 2026.10.08"
    p:$[s like "*..*";".." vs s;s like "* to *";" to " vs s;s like "* - *";" - " vs s;" " vs s];
    p:trim each p;
    :p where 0<count each p];
  if[0h=type x;:raze .z.s each x];
  :enlist x;
  };
needsof:{[a]
  n:$[`needs in key a;a`needs;(::)];
  if[10h=type n;n:@[.j.k;n;{()!()}]];
  if[not 99h=type n;'"needs is an object: tables, dates, syms"];
  n:(`$string key n)!value n;
  / seed with a sentinel so assigning a dict to r[`tables] never promotes r to a keyed table
  r:(enlist `)!enlist (::);
  if[`tables in key n;
    t:n`tables;
    if[not isempty t;
      r[`tables]:$[99h=type t;
        (`$string key t)!{$[isempty x;`symbol$();10h=type x;{`$x where 0<count each x} trim each "," vs x;syms x]} each value t;
        [ts:syms t; ts:ts where not null ts; ts!(count ts)#enlist `symbol$()]]]];
  if[`dates in key n;
    d:n`dates;
    if[not isempty d;
      / dates keyed by table: all of them
      if[99h=type d;d:raze splitdates each value d];
      d:splitdates d;
      if[count d;
        ds:parsedate each d;
        if[any null ds;'"dates: write a date as 2026.10.08, or a range as [\"2026.10.05\",\"2026.10.09\"]"];
        r[`dates]:`date$ds]]];
  if[`syms in key n;
    y:n`syms;
    if[not isempty y;
      ys:$[10h=type y;{`$x where 0<count each x} trim each "," vs y;syms y];
      ys:ys where not null ys;
      if[count ys;r[`syms]:ys]]];
  :(enlist `) _ r;
  };

/ a term's arguments from JSON, read as the types the term declares in the user's brief
termargs:{[s;n;args]
  b:F[`brief] s;
  if[not b 0;'b[1;`reason]];
  t:b[1;`terms];
  / found by its text among the user's own terms: a name that is none of them never becomes a symbol
  i:(string t`term)?n;
  if[i=count t;'"no term ",n," that you can read"];
  n:t[i;`term];
  ps:{[s] $[0=count s;(`symbol$())!"";{(`$x[;0])!raze x[;1]} {":" vs trim x} each "," vs s]} t[i;`params];
  if[0=count ps;:(n;())];
  if[not 99h=type args;'"args is an object of the term's parameters: ",t[i;`params]];
  k:key ps;
  if[count m:k except `$string key args;'"term ",string[n]," needs ",", " sv string m];
  args:(`$string key args)!value args;
  :(n;k!{[t;v] s:$[0h=type v;str each v;enlist str v];
    $[t="s";`$first s;t="S";`$s;t in .Q.A;t$s;(upper t)$first s]}'[ps k;args k]);
  };

/ the calls, each (session needed;function of (user;session;args;ax;k))
calls:(`symbol$())!();
calls[`open]:(0b;{[u;s;a;ax;k] k (1b;string F[`open][u;$[`client in key a;`$str a`client;`api];$[`model in key a;`$str a`model;`]])});
calls[`ask]:(1b;{[u;s;a;ax;k] k (1b;F[`ask][s;str a`question])});
calls[`answered]:(1b;{[u;s;a;ax;k] F[`answered][s;str a`answer]; k (1b;1b)});
calls[`close]:(1b;{[u;s;a;ax;k] F[`close] s; k (1b;1b)});
calls[`brief]:(1b;{[u;s;a;ax;k] F[`briefk][s;ax;k]});
calls[`plan]:(1b;{[u;s;a;ax;k] F[`plank][s;needsof a;ax;k]});
calls[`terms]:(1b;{[u;s;a;ax;k]
  o:(enlist `)!enlist (::);
  if[`q in key a;if[not isempty a`q;o[`q]:str a`q]];
  if[`names in key a;if[not isempty a`names;o[`names]:syms a`names]];
  if[`tables in key a;if[not isempty a`tables;o[`tables]:syms a`tables]];
  if[`limit in key a;if[not isempty a`limit;o[`limit]:`long$a`limit]];
  if[`all in key a;if[not isempty a`all;o[`all]:1b~`boolean$a`all]];
  F[`termsk][s;(enlist `) _ o;ax;k]});
calls[`query]:(1b;{[u;s;a;ax;k]
  if[not `query in key a;:k (0b;"query is required")];
  / seed with a sentinel so autofix (boolean) + save (string) never collide on a typed dict
  o:(enlist `)!enlist (::);
  if[`autofix in key a;o[`autofix]:1b~`boolean$a`autofix];
  if[`save in key a;if[not isempty a`save;if[count str a`save;o[`save]:str a`save;o[`formats]:$[`formats in key a;fmts a`formats;`symbol$()]]]];
  F[`queryk][s;str a`query;(enlist `) _ o;ax;k]});
calls[`term]:(1b;{[u;s;a;ax;k]
  if[not `term in key a;:k (0b;"term is required")];
  r:@[{[s;a;n] (1b;termargs[s;n;$[`args in key a;a`args;()!()]])}[s;a];str a`term;{(0b;x)}];
  if[not r 0;:k r];
  F[`termk][s;r[1;0];r[1;1];()!();ax;k]});
calls[`save]:(1b;{[u;s;a;ax;k] F[`savek][s;str a`receipt;str a`name;$[`formats in key a;fmts a`formats;`symbol$()];ax;k]});
calls[`folder]:(1b;{[u;s;a;ax;k] k (1b;F[`folder][s;$[`folder in key a;str a`folder;""]])});
calls[`files]:(1b;{[u;s;a;ax;k] k (1b;F[`files][s;$[`folder in key a;str a`folder;(::)]])});
calls[`read]:(1b;{[u;s;a;ax;k] k (1b;F[`read][s;str a`path;$[`n in key a;`long$a`n;20]])});
calls[`remove]:(1b;{[u;s;a;ax;k] k (1b;F[`remove][s;str a`path])});
calls[`check]:(1b;{[u;s;a;ax;k] F[`checkk][s;str a`answer;$[`receipts in key a;str each (),a`receipts;()];ax;k]});
calls[`validate]:(1b;{[u;s;a;ax;k] if[not `query in key a;:k (0b;"query is required")]; F[`passk][`validate;s;str a`query;ax;k]});
calls[`estimate]:(1b;{[u;s;a;ax;k] if[not `query in key a;:k (0b;"query is required")]; F[`passk][`estimate;s;str a`query;ax;k]});
calls[`explain]:(1b;{[u;s;a;ax;k] if[not `query in key a;:k (0b;"query is required")]; F[`passk][`explain;s;str a`query;ax;k]});
calls[`dryrun]:(1b;{[u;s;a;ax;k] if[not `query in key a;:k (0b;"query is required")]; F[`dryrunk][s;str a`query;ax;k]});
calls[`rules]:(1b;{[u;s;a;ax;k] k F[`rules] s});
calls[`history]:(1b;{[u;s;a;ax;k] k F[`history][s;$[`n in key a;`long$a`n;15]]});
calls[`primer]:(0b;{[u;s;a;ax;k] k (1b;F[`fullprimer][])});
calls[`sessions]:(0b;{[u;s;a;ax;k] k (1b;F[`sessionsof] u)});
calls[`messages]:(1b;{[u;s;a;ax;k] k (1b;F[`messagesof] s)});
calls[`savemessages]:(1b;{[u;s;a;ax;k] k (1b;F[`savemessages][s;$[`title in key a;str a`title;""];a`messages])});
calls[`info]:(0b;{[u;s;a;ax;k] k (1b;info u)});
calls[`receipt]:(1b;{[u;s;a;ax;k] if[not `id in key a;:k (0b;"id is required")]; F[`receiptk][s;str a`id;ax;k]});
calls[`feedback]:(1b;{[u;s;a;ax;k] k (1b;F[`feedback][s;(`session) _ a])});

/ admin calls, over IPC only, from a login in admins
admincalls:`suggestions`alerts`metrics`purge;

dispatch:{[u;c;a;ax;k]
  / call c with args a for user u, answering k. The session is a's, or given apart as a's
  / sessionid by a transport that knows it (MCP): a dictionary of arguments may be a table in
  / disguise - q makes a list of like dictionaries one - and cannot take another key
  if[not 99h=type a;a:()!()];
  a:(`$string key a)!value a;
  s:$[`session in key a;sid a;0Ng];
  if[c in key calls;if[calls[c;0]and null s;:k (0b;"call ",string[c]," needs a session: call open first")]];
  dispatchin[u;s;c;a;ax;k];
  };

/ dispatch, for a transport that holds the session apart from the arguments. Each call is logged
/ as it is answered: who, what, how long, and how it ended
dispatchin:{[u;s;c;a;ax;k]
  if[not c in key calls;:k (0b;"unknown call: ",string c)];
  if[not 99h=type a;a:()!()];
  a:(`$string key a)!value a;
  x:calls c;
  if[x 0;
    o:@[F`userof;s;{`}];
    if[not o~u;:k (0b;"no session ",string[s]," of yours")]];
  k:logged[u;s;c;.z.p;k];
  r:.[{[f;u;s;a;ax;k] f[u;s;a;ax;k];1b};(x 1;u;s;a;ax;k);internal c];
  if[not 1b~r;k r];
  };
/ what call c signalled, as a failure. A message in words says what it means; a bare word such as
/ type is q failing inside agenticq, which would pass for a mistake in the caller's query. Say
/ whose it is, and log it
internal:{[c;m]
  m:$[10h=type m;m;-3!m];
  if[(" " in m)or 0=count m;:(0b;m)];
  lg.ev[`error;`internal;`call`error!(c;m)];
  :(0b;"agenticq: internal error in ",string[c],": ",m," - a fault in agenticq, not in the request");
  };
logged:{[u;s;c;t0;k;r]
  d:$[99h<>type r 1;()!();11h=type key r 1;r 1;()!()];
  st:$[not r 0;`error;`status in key d;d`status;`ok];
  lg.ev[`info;`call;`user`call`session`ms`status`code!(u;c;s;`long$(.z.p-t0)%1e6;st;$[`code in key d;d`code;`])];
  k r;
  };

/ dispatch, waiting for the answer
dispatchsync:{[u;c;a] .z.m.out:(); dispatch[u;c;a;0b;{[x] .z.m.out:enlist x}]; if[0=count out;'"agenticq: no answer from ",string c]; :first out;};
out:();

/ ------------------------------------------------------------------ tools
/ the tools an agent is given, for MCP and for the browser chat: one definition of each

prop:{[t;d] :`type`description!(t;d);};
tooldefs:(
  (`brief;"What you may read: tables, columns and their types, partition column, row filter, the dates and values you can see (shape), limits, the business's terms, and whether you may save results. Call it before writing q.";()!();());
  (`ask;"Start a new question. Call it with the user's question before the queries that answer it, so they are recorded together.";enlist[`question]!enlist prop["string";"The user's question, as asked"];enlist "question");
  (`plan;"Check a question can be answered before writing q: the tables and columns it needs, its dates and symbols. Says what you cannot see, and which terms fit.";enlist[`needs]!enlist (`type`description`properties!("object";"What the question needs";`tables`dates`syms!(prop["object";"table -> ALL columns the question needs (include requested columns even if absent from your schema, e.g. {\"orders\":[\"algo\",\"arrivalPx\"],\"depth\":[\"bid3\"]}) so plan can report permission gaps upfront"];`type`items`description!("array";enlist[`type]!enlist "string";"Dates needed: [\"2026.10.08\"] or a range [\"2026.10.05\",\"2026.10.09\"]");`type`items`description!("array";enlist[`type]!enlist "string";"Symbols the question names"))));enlist "needs");
  (`terms;"Search or fetch the business's terms (formulas, q examples, parameters, caveats) on demand. Pass q for relevance-scored search across names, meanings, formulas, q examples and caveats; names for exact terms; tables to filter; or all:true to pull every full term definition.";`q`names`tables`limit`all!(prop["string";"Keywords to search across term names, meanings, formulas, q examples and caveats (returns relevance score and matched keywords)"];`type`items`description!("array";enlist[`type]!enlist "string";"Exact term names to fetch");`type`items`description!("array";enlist[`type]!enlist "string";"Filter to terms using these tables");prop["integer";"Max terms to return (default 6)"];prop["boolean";"Set true to pull the full definitions of all terms"]);());
  (`query;"Run a q-SQL query, or a script of named steps (r1:select ...; r2:select ...; r1 lj r2) where a later step names an earlier one. Every step is checked before any runs. Returns the first rows, the full row count, what qsp ran, and a receipt - or, refused, the reason, its code and kind, the step that failed (step, line, statement), where in it q's error is (at), fixes qsp has already allowed, names you may have meant, and whether you sent it before.";`query`save!(prop["string";"One q-SQL query, or named steps then what they make, one to a line or separated by ;"];prop["string";"Optional: save the result to your workspace under this name"]);enlist "query");
  (`term;"Run one of the business's terms (from brief) with its parameters. Returns what query returns.";`term`args!(prop["string";"The term's name"];prop["object";"Its parameters by name, e.g. {\"date\":\"2026.10.08\",\"sym\":\"NVDA\"}"]);enlist "term");
  (`save;"Save a result to your workspace, as q, and as csv, json or parquet for other tools, with its receipt beside it.";`receipt`name`formats!(prop["string";"The receipt id of the result"];prop["string";"A file name: letters, digits, _ - ."];(`type`items`description!("array";enlist[`type]!enlist "string";"Extra formats: csv, json, parquet")));`receipt`name);
  (`answered;"Record the answer you gave to the question ask started, as the user saw it. Call it once, last: it closes the turn, so its queries and refusals count in the learning metrics.";enlist[`answer]!enlist prop["string";"The answer as given"];enlist "answer");
  (`files;"List your workspace, or a folder in it.";enlist[`folder]!enlist prop["string";"A folder, or empty for the top"];());
  (`read;"Read back a saved result: its first rows, row count and receipt.";`path`n!(prop["string";"The file, as files lists it"];prop["integer";"How many rows (default 20)"]);enlist "path");
  (`check;"Check an answer before giving it: every number in it is looked for in the results of the receipts it cites. Each comes back matched, derived or unsupported.";`answer`receipts!(prop["string";"Your answer"];(`type`items`description!("array";enlist[`type]!enlist "string";"The receipt ids it relies on")));`answer`receipts);
  (`validate;"Whether a query would be allowed, without running it, and why not.";enlist[`query]!enlist prop["string";"One q-SQL query"];enlist "query");
  (`estimate;"How big a query is before it runs: rows and bytes read and returned, against the limits, with a verdict.";enlist[`query]!enlist prop["string";"One q-SQL query"];enlist "query");
  (`dryrun;"Check a query or script and size it without running anything: every step validated, then estimated against the limits (rows and bytes, a verdict: fits, large, toobig). The first refused step comes back with its reason and the fixes qsp allows. Call it before query when a query reads several days, joins, or is a script.";enlist[`query]!enlist prop["string";"One q-SQL query, or a script of named steps"];enlist "query");
  (`explain;"The query as qsp would run it, with the row filter and columns in place.";enlist[`query]!enlist prop["string";"One q-SQL query"];enlist "query");
  (`rules;"qsp's rules for writing q it accepts, each with examples and the refusal it produces.";()!();());
  (`primer;"How to answer through agenticq, and how to write q that qsp accepts, as markdown.";()!();()));

tools:{[] :{[t] `name`description`inputSchema!(string t 0;t 1;(`type`properties!("object";$[count t 2;t 2;()!()])),$[count t 3;enlist[`required]!enlist (),t 3;()!()])} each tooldefs;};

/ ------------------------------------------------------------------ info
/ who the user is, the tools, the version: the edge adds its models and how its users sign in

info:{[u]
  :`user`version`tools`workspace`primerversion!(u;F[`version];tools[];not null C`workspaceroot;F[`primerversion][]);
  };

/ ------------------------------------------------------------------ IPC

ipc:{[x]
  / (`.agenticq;call;args) from q. A gateway login may name the user in args; anyone else is
  / themselves. An admin login may make the admin calls. The edge service sends (`.agenticq.edge;..)
  if[0=.z.w;:before[`.z.pg] x];
  if[(not null C`pulseuser)and .z.u~C`pulseuser;'"notification login only"];
  if[(type x) in 0 11h;if[(first x)~`.agenticq.edge;:edge . 1_x]];
  if[not (type x) in 0 11h;'"agenticq: send (`.agenticq;call;args)"];
  if[not (first x)~`.agenticq;'"agenticq: send (`.agenticq;call;args)"];
  c:x 1;
  a:$[2<count x;x 2;()!()];
  me:.z.u;
  if[c in admincalls;
    if[not me in C`admins;lg.ev[`warn;`admin.refused;`user`call!(me;c)];'"agenticq: ",string[c]," is for admin logins only"];
    lg.ev[`info;`admin;`user`call!(me;c)];
    :F[c] . $[c~`metrics;enlist $[99h=type a;$[`by in key a;a`by;`];`];enlist (::)]];
  u:$[me in C`gateways;$[99h=type a;$[`user in key a;a`user;me];me];me];
  r:dispatchsync[u;c;a];
  if[r 0;:r 1];
  'str $[99h=type r 1;r[1;`reason];r 1];
  };

/ ------------------------------------------------------------------ the edge
/ the edge service (edge/, Python) answers HTTP, MCP and the browser's websocket, and runs the model
/ proxy; agenticq answers it over IPC. It logs in as one of the edges logins and names the user, as a
/ gateway does: it has authenticated them. (`.agenticq.edge;op;user;payload), payload a JSON string:
/   call      {call, args, session?} -> {ok, data | error}: answered by deferred response (-30!), so
/             this process serves others while the query runs. One request at a time per handle:
/             the edge keeps a pool of connections
/   tools     the tool definitions, for MCP and the chat
/   info      who the user is, the tools, the version (the edge adds its models)
/   primer    the primer, as MCP's instructions
/   usage     {session, model, tokensin, tokensout, ms}: a model request's tokens, for the budget
/   spent     the user's model tokens in the last day
/   health    qsp's health, for /healthz
/   subscribe this handle is sent the user's monitors, their results and alerts
/   monitor   {action, ...}: the user's monitors (monitor/: list, start, pause, resume, modify ...)
/   isuser    {login}: whether login is one of the policy's users - a board is handed only to one
/   download  {path} -> (1b;bytes) or (0b;message), a file from the user's workspace: not JSON
/ Every answer but download is a JSON string

edgewait:(`int$())!`boolean$();   / handles with a deferred answer outstanding

/ answer handle w's deferred request with r, once: a handle the edge has since closed is skipped
edgeanswer:{[w;r]
  if[not w in key edgewait;:()];
  .z.m.edgewait:(enlist w) _ edgewait;
  @[-30!;(w;0b;json r);{lg.ev[`warn;`edge.answer;enlist[`error]!enlist x]}];
  };

edgeok:{[r] :$[r 0;`ok`data!(1b;r 1);`ok`error!(0b;r 1)];};

edge:{[op;u;p]
  if[not .z.u in C`edges;lg.ev[`warn;`edge.refused;`user`op!(.z.u;op)];'"agenticq: ",string[.z.u]," is not an edge login"];
  u:$[-11h=type u;u;`$str u];
  if[null u;'"agenticq: the edge must name the user"];
  / a JSON string: a symbol would be interned, and every payload kept in memory for good
  if[not 10h=type p;'"agenticq: the edge's payload is a JSON string"];
  a:@[.j.k;p;{()!()}];
  if[not 99h=type a;a:()!()];
  a:(`$string key a)!value a;
  if[op~`call;
    w:.z.w;
    .z.m.edgewait[w]:1b;
    -30!(::);
    / the call, found by its text among the calls: an unknown name never becomes a symbol
    cs:str a`call;
    c:$[any cs~/:string key calls;`$cs;`unknown];
    args:$[`args in key a;a`args;()!()];
    k:{[w;r] edgeanswer[w;edgeok r]}[w];
    s:$[`session in key a;sid a;0Ng];
    r:@[{[u;c;args;s;k] $[null s;dispatch[u;c;args;1b;k];dispatchin[u;s;c;args;1b;k]];1b}[u;c;args;s];k;{(0b;x)}];
    if[not 1b~r;k r];
    :()];
  / Findings run under the same user, limits and signed result contract as monitors.
  / Only the edge receives full rows. The ordinary query API keeps its row cap.
  if[op~`evidence;
    w:.z.w;
    .z.m.edgewait[w]:1b;
    -30!(::);
    k:{[w;r] edgeanswer[w;edgeok r]}[w];
    r:@[{[u;q;k] F[`monrun][u;q;k];1b}[u;str a`query];k;{(0b;x)}];
    if[not 1b~r;k r];
    :()];
  if[op~`subscribe;:json mon.subscribe[u;.z.w]];
  if[op~`monitor;:json mon.command[u;a]];
  if[op~`tools;:json tools[]];
  if[op~`info;:json info u];
  if[op~`primer;:json F[`primer][]];
  / the agent's: agenticq's method, then qsp's on writing q it accepts
  if[op~`fullprimer;:json F[`fullprimer][]];
  if[op~`health;:json F[`health][]];
  / compared as text: a name that is no one is never interned as a symbol
  if[op~`isuser;:json any (string F[`users][])~\:str a`login];
  if[op~`spent;:json F[`spent] u];
  if[op~`usage;
    / a session that is not the user's is not charged: the usage is the user's alone
    s:sid a; if[not null s;if[not u~@[F`userof;s;{`}];s:0Ng]];
    F[`usage][s;u;`$str a`model;`long$0^a`tokensin;`long$0^a`tokensout;`long$0^a`ms];
    :json 1b];
  if[op~`download;:.[{[u;p] F[`download][u;p]};(u;str a`path);{(0b;x)}]];
  '"agenticq: no edge op ",string op;
  };

ipcasync:{[x]
  / a qsp backend's reply to an async call; nothing else is taken asynchronously
  if[0=.z.w;:before[`.z.ps] x];
  if[(not null C`pulseuser)and .z.u~C`pulseuser;if[x~"pulse";mon.pulse[]];:()];
  if[F[`isreply][.z.w;x];:F[`incoming] x];
  };

login:{[u;p]
  / .z.pw: a login from this machine unless public, that is a user of the policy, a gateway, an
  / admin or an edge. Its password is checked by a .z.pw installed before, or
  / by -u/-U, which q checks before .z.pw: with neither, nothing would, and it is refused
  why:$[not C[`public] or .z.a=loopback;"not from this machine";
    not ((not null C`pulseuser)and u~C`pulseuser)or(u in C`gateways)or(u in C`admins)or(u in C`edges)or u in F[`users][];"not a login of the policy";
    `.z.pw in key before;$[before[`.z.pw][u;p];"";"password"];
    passwords;"";"nothing checks passwords: start q with -u/-U"];
  if[count why;lg.ev[`warn;`login.refused;`user`addr`reason!(u;addr[];why)]];
  :0=count why;
  };
passwords:any .z.X in ("-u";"-U");

/ ------------------------------------------------------------------ install

/ .z.ts: agenticq's timer work, then whatever ran before - at its own interval. agenticq's timer
/ runs every second, for its monitors; a host whose .z.ts ran every minute still has it run every
/ minute (hostms, the host's \t when agenticq took over; a timer that was off runs it every 10 s, as
/ agenticq always has)
hostms:0;
hostnext:0Np;
tick:{[x]
  @[F`tick;::;{lg.ev[`error;`timer;enlist[`error]!enlist x]}];
  if[`.z.ts in key before;
    if[(null hostnext)or .z.p>=hostnext;
      .z.m.hostnext:.z.p+(1000|$[hostms;hostms;10000])*0D00:00:00.001;
      before[`.z.ts] x]];
  };

closed:{[w] mon.drop w;F[`dropped] w; .z.m.edgewait:(enlist w) _ edgewait; if[`.z.pc in key before;before[`.z.pc] w];};

/ HTTP and websockets: q's own handlers would serve files and evaluate q from a URL
nohttp:{[x] :.h.hn["404 Not Found";`txt;"agenticq answers over IPC only: the browser chat, MCP and the JSON api are the edge service's (edge/)"];};
nows:{[x] neg[.z.w] "agenticq answers over IPC only"; hclose .z.w;};

handlers:`.z.ph`.z.pp`.z.pm`.z.ws`.z.pg`.z.ps`.z.pw`.z.pc`.z.ts;

install:{[f;cfg]
  / take over the message handlers, keeping each one that was there, and answer with f's calls
  .z.m.F:f;
  .z.m.C:cfg;
  .z.m.hostms:system"t";
  .z.m.hostnext:0Np;
  have:handlers where {@[{value x;1b};x;0b]} each handlers;
  .z.m.before:have!value each have;
  if[not `.z.pg in key before;.z.m.before[`.z.pg]:value];
  if[not `.z.ps in key before;.z.m.before[`.z.ps]:value];
  .z.ph:nohttp;
  .z.pp:nohttp;
  .z.pm:nohttp;
  .z.ws:nows;
  .z.pg:ipc;
  .z.ps:ipcasync;
  .z.pw:login;
  .z.pc:closed;
  .z.ts:tick;
  };

export:([install;tools;dispatch;dispatchsync;calls;admincalls;json;edge]);
