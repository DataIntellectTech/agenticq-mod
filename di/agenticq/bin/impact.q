/ Offline only. Each policy and its trusted defs.q run in a fresh process.
out:hsym `$getenv `AQ_IMPACT_OUT;
emit:{[v] out 0: enlist .j.j v;exit 0};
storepath:getenv `AQ_IMPACT_STORE;
if[count storepath;
  records:();
  mf:hsym `$storepath,"/monitors";
  if[not ()~key mf;
    jobs:first get mf;
    records,:{[j] ([owner:string j`owner;kind:"monitor";name:string j`id;query:j`query])} each value jobs];
  jf:hsym `$storepath,"/agenticq.log";
  if[not ()~key jf;
    if[any {[f;s] not ()~key hsym `$(1_string f),s}[jf] each ("#";"##");'"Invalid mapped journal"];
    if[not -7h=type -11!(-2;jf);'"Use a complete offline journal snapshot"];
    entries:get jf;
    selected:{[e] if[not 2=count e;:0b]; :first[e] in `queries`turns} each entries;
    entries:entries where selected;
    rows:{[es;tbl] :last each es where tbl=first each es}[entries];
    turns:rows `turns;
    qs:rows `queries;
    if[(count turns)and count qs;
      turns:0!select question:last question by session,turn from turns where not null answered;
      qs:0!select owner:last user,query:last text by session,turn from qs where status=`ok;
      qs:qs ij (`session`turn xkey turns);
      records,:{[r] ([owner:string r`owner;kind:"answer";name:r`question;query:r`query])} each qs]];
  emit records];
qsp:use`di.qsp;
learn:use`di.agenticq.learn;
tree:use`di.qsp.core.tree;
work:.j.k raze read0 hsym `$getenv `AQ_IMPACT_IN;
dbpath:getenv `AQ_IMPACT_DB;
if[count dbpath;system "l ",dbpath];
pol:qsp.fromfiles getenv `AQ_IMPACT_POLICY;
runresults:enlist["1"]~getenv `AQ_IMPACT_MEASURE;
measure:{[u;need;q]
  res:qsp.run[pol;u;q];
  hash:raze string md5 "c"$-8!res;
  if[not need;:(hash;())];
  if[99h=type res;if[98h=type key res;res:0!res]];
  :(hash;$[(98h=type res)and 10000>=count res;res;()])
  };
inspect:{[r]
  u:`$r`owner;
  q:r`query;
  info:@[learn.generalise;q;{("";"";"")}];
  tabs:@[{" " sv string tree.basetables parse x};q;{""}];
  rw:@[{[u;q] (1b;raze string md5 "c"$-8!qsp.explain[pol;u;q])}[u];q;{(0b;"")}];
  h:$[runresults and first rw;@[measure[u;r`need];q;{("error";())}];("";())];
  :`allowed`rewrite`digest`template`params`example`tables`observations!(first rw;last rw;first h;info 0;info 1;info 2;tabs;last h)
  };
emit inspect each work;

