/ di.agenticq.learn - what agents' sessions teach: terms to define, probing to look at, metrics
/   candidates[turns;queries;cfg]       queries agents struggled to write, as terms.csv rows
/   alerts[queries;cfg;now]             query patterns that look like probing for hidden data
/   metrics[sessions;turns;queries;checks;by]
/ Everything here reads the store and writes nothing to a policy: a candidate term is a proposal
/ for an admin, and an alert is for an admin to look at, never for the agent to see

tree:use`di.qsp.core.tree;

/ ------------------------------------------------------------------ the literals in a query
/ a query generalised: each literal - a date, a time, a number, a symbol or a list of symbols -
/ replaced by a placeholder, named for the column it is compared with where there is one

/ (start;length;type) of each literal in query text q, outside strings
literals:{[q]
  n:count q;
  r:();
  i:0;
  while[i<n;
    c:q i;
    pc:$[i>0;q i-1;" "];
    $[c="\"";
        [j:i+1;while[(j<n)and not "\""=q j;j+:$["\\"=q j;2;1]];i:j+1];
      c="`";
        [j:i;k:0;while[(j<n)and "`"=q j;k+:1;j+:1;while[(j<n)and (q j) in .Q.an,".:/";j+:1]];
          r,:enlist (i;j-i;$[k>1;"S";"s"]);i:j];
      (c in .Q.n)and not pc in .Q.an,".";
        [j:i;while[(j<n)and (q j) in .Q.n,".:DdTtpnjhfei";j+:1];
          t:q i+til j-i;
          ty:$[t like "????.??.??D*";"p";t like "????.??.??";"d";t like "*D*";"n";":" in t;"t";"." in t;"f";"j"];
          / a list of numbers or dates, space-separated, is one literal
          go:1b;
          while[go and (j<n)and(q j)=" ";
            k:j+1;
            $[(k<n)and (q k) in .Q.n;
              [l:k;while[(l<n)and (q l) in .Q.n,".:DdTtpnjhfei";l+:1];j:l;ty:upper ty];
              go:0b]];
          r,:enlist (i;j-i;ty);i:j];
      i+:1]];
  :r;
  };

/ the column a literal at position p of q is compared with: the identifier before the operator
contextof:{[q;p]
  j:p-1;
  while[(j>=0)and (q j) in " =<>~"; j-:1];
  / within, in, like
  w:j;
  while[(w>=0)and (q w) in .Q.a; w-:1];
  op:q (w+1)+til j-w;
  if[op in ("within";"in";"like");j:w;while[(j>=0)and (q j)=" ";j-:1]];
  e:j;
  while[(j>=0)and (q j) in .Q.an,"_"; j-:1];
  :$[e>j;`$q (j+1)+til e-j;`];
  };

/ (template;params;values) for query text q: each literal a {name} placeholder
generalise:{[q]
  ls:literals q;
  if[0=count ls;:(q;"";"")];
  nm:{[q;l] c:contextof[q;l 0]; $[null c;`p;c]}[q] each ls;
  / a name that repeats is numbered: date1, date2
  c:count each group nm;
  seen:(`symbol$())!`long$();
  r:`symbol$();
  i:0;
  while[i<count nm;
    x:nm i;
    seen[x]:1+0^seen x;
    r,:$[1<c x;`$string[x],string seen x;x];
    i+:1];
  nm:r;
  tx:{[q;ls;nm] i:count ls; while[i>0; i-:1; l:ls i; q:(l[0]#q),"{",string[nm i],"}",(sum 2#l)_q]; :q}[q;ls;nm];
  ps:"," sv {[n;t] string[n],":",t}'[nm;ls[;2]];
  vl:"," sv {[q;l] v:q l[0]+til l 1; $[l[2] in "sS";" " sv 1_"`" vs v;v]}[q] each ls;
  :(tx;ps;vl);
  };

/ ------------------------------------------------------------------ term mining

/ how many selects, execs and updates query text q nests
depth:{[q] x:@[parse;q;{`fail}]; :$[`fail~x;0;{$[tree.isquery x;1+max 0,.z.s each x;0h=type x;max 0,.z.s each x;0]} x];};

candidates:{[turns;queries;cfg]
  / queries agents struggled to write, generalised, grouped and counted: what an admin might
  / define as a term. A turn counts when it was answered after two or more refusals or errors,
  / or its answer's query nests three or more selects
  / built with flip, as tables is a reserved word and cannot name a column in a table literal
  c:`term`meaning`formula`q`tables`caveat`params`example`evidence;
  e:flip c!(count c)#enlist ();
  t:select from turns where not null answered;
  if[0=count t;:e];
  q:select from queries where status in `ok`refused`error;
  / per turn: the last query that ran, and how many were refused before it
  per:{[q;s;n]
    x:select from q where session=s,turn=n;
    ok:select from x where status=`ok;
    if[0=count ok;:()];
    f:last ok;
    bad:count select from x where time<f`time,status in `refused`error;
    :enlist `session`user`text`bad`depth!(s;f`user;f`text;bad;depth f`text)}[q]'[t`session;t`turn];
  per:raze per;
  if[0=count per;:e];
  per:select from per where (bad>=2)or depth>=3;
  if[0=count per;:e];
  g:generalise each per`text;
  per:update tpl:g[;0],params:g[;1],example:g[;2] from per;
  gr:select sessions:count distinct session,users:count distinct user,refused:sum bad,example:last example,
    params:last params,qs:count i by tpl from per;
  gr:select from gr where sessions>=cfg`minsessions,users>=cfg`minusers;
  if[0=count gr;:e];
  gr:0!gr;
  qs:{[t;per;tp] ss1:exec session from per where tpl~\:tp; :distinct exec question from t where session in ss1;}[t;per] each gr`tpl;
  tb:{[x] " " sv string tree.basetables @[parse;x;{()}]} each gr`tpl;
  n:count gr;
  :flip c!({`$"candidate",string x} each 1+til n;n#enlist "";n#enlist "";gr`tpl;tb;n#enlist "";gr`params;gr`example;
    {[g;qs] ", " sv (string[g`sessions]," sessions";string[g`users]," users";
      string[g`refused]," refusals before an answer";"asked as: ","; " sv 3 sublist qs)}'[gr;qs]);
  };

/ ------------------------------------------------------------------ probe alerts

alerts:{[queries;cfg;now]
  / per user, in the window before now: refusals naming many distinct hidden names - guessing at
  / them - many refusals and no answer, and a gateway naming users outside its scope
  e:([]time:`timestamp$();user:`symbol$();session:`guid$();signal:`symbol$();detail:());
  w:select from queries where time>now-cfg`alertwindow,status in `ok`refused`error;
  if[0=count w;:e];
  names:select n:count distinct subject,last session by user from w where code in `columns.unknown`tables.unknown;
  names:select from names where n>=cfg`alertnames;
  stuck:select n:count i,ok:sum status=`ok,last session by user from w where status<>`plan;
  stuck:select from stuck where (n-ok)>=cfg`alertrefusals,ok=0;
  scope:select n:count i,last session by user from w where code=`users.outofscope;
  r:e;
  if[count names;r,:([]time:(count names)#now;user:exec user from 0!names;session:exec session from 0!names;
    signal:`hiddennames;detail:{"refused ",string[x]," distinct hidden table or column names"} each exec n from 0!names)];
  if[count stuck;r,:([]time:(count stuck)#now;user:exec user from 0!stuck;session:exec session from 0!stuck;
    signal:`stuck;detail:{string[x]," refusals and no answer"} each exec n from 0!stuck)];
  if[count scope;r,:([]time:(count scope)#now;user:exec user from 0!scope;session:exec session from 0!scope;
    signal:`outofscope;detail:{string[x]," queries naming users outside a gateway's scope"} each exec n from 0!scope)];
  :r;
  };

/ ------------------------------------------------------------------ metrics

metrics:{[sessions;turns;queries;checks;by]
  / one row per value of by (`model, `client or `user, or ` for all): how agents did
  q:select from queries where status in `ok`refused`error;
  pl:select from queries where status=`plan;
  s:select session:id,model,client,user from sessions;
  t:select from turns where not null answered;
  t:t lj `session xkey s;
  g:$[null by;(count t)#`all;t by];
  t:update grp:g from t;
  if[0=count t;:([]grp:`symbol$();turns:`long$();firsttry:`float$();perturn:`float$();refusals:`float$();
    fixuptake:`float$();repeats:`float$();traced:`float$();planned:`float$())];
  per:{[q;pl;ck;s;n]
    x:select from q where session=s,turn=n;
    ok:x`status;
    hs:x`hash;
    refusedbefore:{[hs;ok;i] any (hs i)~/:(i#hs) where not `ok=i#ok}[hs;ok] each til count hs;
    taken:{[x;i] $[i=0;0b;count x[i-1;`offer1];x[i;`text]~x[i-1;`offer1];0b]}[x] each til count x;
    c:select from ck where session=s,turn=n;
    :`ft`n`refused`offered`taken`repeats`numbers`traced`planned!(
      $[count ok;`ok=first ok;0b];count ok;sum not `ok=ok;sum 0<x`offered;sum taken;sum refusedbefore;
      count c;sum c[`verdict] in `matched`derived;0<count select from pl where session=s,turn=n)}[q;pl;checks]'[t`session;t`turn];
  t:t,'per;
  :0!select turns:count i,firsttry:avg `float$ft,perturn:avg `float$n,refusals:avg `float$refused,
    fixuptake:(sum taken)%1|sum offered,repeats:(sum repeats)%1|sum n,traced:(sum traced)%1|sum numbers,
    planned:avg `float$planned by grp from t;
  };

export:([candidates;alerts;metrics;generalise;literals]);
