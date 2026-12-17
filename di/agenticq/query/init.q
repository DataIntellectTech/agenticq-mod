/ di.agenticq.query - a query's text and its result, as agenticq reads and bounds them
/   script[q]                 (names;bodies) of a query written as named steps, or () for one query
/   stmts[q]  named[x]        its statements, and a statement's name
/   expand[d;x]  expandall[sc]   step names replaced by their queries, in parentheses
/   qnames                    q's own names: no step may take one
/   shape[cf;v]               a result as the caller sees it, bounded by cf's rowcap, cellcap, resultbytes
/   lintresult[cf;q;v;sh]     notes on a result that looks wrong: truncated, empty, all zero, nulls
/   unbyprior[q]              its selects that compare a row with the one beside it, with no by
/   didyoumean[br;s]  tableswith[br;s]   names a refused name might have meant; tables with a column
/   cellsof[v]                a result's cells, rows times columns
/ All pure: functions of their arguments, read and change nothing

/ the statements of q: split at a ; or a line that starts at the margin, outside brackets. q's
/ tokeniser signals on text whose brackets do not pair: that is one statement, for qsp to refuse
/ with what is wrong, not a fault here
stmts:{[q]
  t:@[-4!;q;()];
  if[0=count t;:enlist q];
  d:sums (t in enlist each "([{")-t in enlist each ")]}";
  e:(d=0)&(t~\:enlist ";")|{$[count x;(all x in " \t\r\n")&"\n"=last x;0b]} each t;
  p:(0,where e) cut t;
  / a ; at the end of a line is two separators with nothing between them: drop the empty
  / statements, which raze to () rather than ""
  r:{trim raze x} each (enlist first p),1_/:1_p;
  :r where 0<count each r;
  };
/ (name;body) of a statement name:body, or () when it has no name
named:{[x]
  t:@[-4!;x;()];
  if[3>count t;:()];
  if[not (t[1]~enlist ":")and(first t 0) in .Q.a,.Q.A;:()];
  if[not all (t 0) in .Q.an;:()];
  :(`$t 0;trim (1+count t 0)_x);
  };
/ (names;bodies) of a script - the last one's name may be null - or () when q is one query
script:{[q]
  if[2>count xs:stmts q;:$[count n:named q;(enlist n 0;enlist n 1);()]];
  ns:named each xs;
  if[any 0=count each -1_ns;:()];
  :((-1_ns[;0]),$[count last ns;last[ns] 0;`];(-1_ns[;1]),enlist $[count last ns;last[ns] 1;last xs]);
  };
/ q's own names - its keywords and the .q functions (sv, xrank, aj0, til ...): no step may take one
qnames:(.Q.res,key .q) except `;

/ x with each step name in d replaced by its query, in parentheses
expand:{[d;x] :raze {[d;t] $[(`$t) in key d;"(",d[`$t],")";t]}[d] each @[-4!;x;enlist x];};
/ each step of script sc as it would run: earlier step names expanded
expandall:{[sc] :last {[a;x] b:expand[a 0;x 1]; ((a 0),(enlist x 0)!enlist b;(a 1),enlist b)}/[((`symbol$())!();());flip sc];};

/ a result as the caller sees it: the first rowcap rows, its full row count, columns and types.
/ What is sent back is bounded three ways, and truncated says when any cut it: rowcap rows (or
/ items of a list), cellcap items of a list in any one cell, and resultbytes of JSON in all
shape:{[cf;v]
  t:$[99h=type v;$[98h=type key v;0!v;()];98h=type v;v;()];
  if[count t;
    m:0!meta t;
    r:cf[`rowcap] sublist t;
    / a cell holding a list - a column a by query did not aggregate - trimmed to cellcap items
    c:cols[r] where 0h=type each value flip r;
    trimmed:0b;
    if[count c;
      long:{[n;col] any n<{$[0<=type x;count x;0]} each col}[cf`cellcap] each r c;
      if[any long;trimmed:1b;r:![r;();0b;(c where long)!{[n;c] (each;{[n;x] $[(0<=type x)&n<count x;n#x;x]}[n];c)}[cf`cellcap] each c where long]]];
    / and rows shed until the JSON fits
    while[(1<count r)&cf[`resultbytes]<count .j.j r;r:(floor 0.5*count r)#r;trimmed:1b];
    :`result`rows`columns`types`truncated`cellscut!(r;count t;m`c;m`t;trimmed|cf[`rowcap]<count t;trimmed)];
  if[(98h=type v)or 99h=type v;:`result`rows`columns`types`truncated!(v;0;cols v;"";0b)];
  / a list: its first rowcap items, as for a table's rows
  if[(0<=type v)&cf[`rowcap]<count v;:`result`rows`columns`types`truncated!(cf[`rowcap] sublist v;count v;`symbol$();enlist .Q.t abs type v;1b)];
  :`result`rows`columns`types`truncated!(v;count v;`symbol$();enlist .Q.t abs type v;0b);
  };

/ the names a refused name might have meant: the user's own tables and columns, nearest first
lev:{[a;b]
  / Levenshtein distance between strings a and b
  a:lower a; b:lower b;
  if[0=count a;:count b];
  if[0=count b;:count a];
  r:til 1+count b;
  i:0;
  while[i<count a;
    n:enlist i+1;
    j:0;
    while[j<count b;
      n,:min ((n j)+1;(r j+1)+1;(r j)+not (a i)=b j);
      j+:1];
    r:n;
    i+:1];
  :last r;
  };
/ the functions that read the row before or after another, as q defines them: in a select or update
/ with no by they run down the whole column. A note, never a refusal: one series needs no by
priors:.q`prev`next`deltas`ratios`xprev`differ;
/ the select, exec and update nodes of a parse tree, at any depth
qnodes:{[x]
  if[99h=type x;:raze .z.s each value x];
  if[0h<>type x;:()];
  me:$[(5<=count x)&(7>=count x)&(first x)~(?);1b;(5=count x)&(first x)~(!);1b;0b];
  :(me#enlist x),raze .z.s each x;
  };
/ every leaf of a parse tree
leaves:{[x] :$[99h=type x;raze .z.s each value x;0h=type x;raze .z.s each x;enlist x];};
/ the select, exec and update nodes of query q that use a prior with no by, and do not pin a symbol
/ column to one value (sym=`X: one series). A statement q will not parse is left to qsp to refuse
unbyprior:{[q]
  ps:@[parse;;::] each stmts q;
  ns:raze qnodes each ps where 0h=type each ps;
  :ns where {[n]
    b:n 3;
    if[not (b~0b)|(b~1b)|(b~())|(99h=type b)&0=count b;:0b];
    if[not any {[l] any l~/:priors} each leaves (n 2;n 4);:0b];
    one:{[c] $[0h<>type c;0b;3<>count c;0b;not (first c)~(=);0b;(11h=type c 2)&1=count c 2]};
    :not any one each {$[0h=type x;enlist[x],raze .z.s each x;()]} n 2;
    } each ns;
  };

didyoumean:{[br;s]
  if[0=count s;:`symbol$()];
  / not the refused name itself: a column of another table is in tableswith
  names:(distinct (br[`tabs;`tbl]),raze br[`tabs;`columns]) except `$s;
  d:lev[s] each string names;
  ok:d<=2|(count s) div 3;
  :3 sublist names (iasc d) where ok iasc d;
  };
/ the user's tables that have column s: a column refused where it was read from the wrong table
tableswith:{[br;s] if[0=count s;:`symbol$()]; :br[`tabs;`tbl] where (`$s) in/: br[`tabs;`columns];};

/ lightweight domain-agnostic analytical lints on ok query results (never blocking)
lintresult:{[cf;q;v;sh]
  ns:();
  if[(1b~sh`truncated)&(count sh`result)<sh`rows;
    ns,:enlist "Result truncated to ",string[count sh`result]," of ",string[sh`rows]," rows - aggregate, sort, or filter in q before ranking or summing."];
  if[1b~sh`cellscut;
    ns,:enlist "Some cells held a list, cut here to ",string[cf`cellcap]," items: a by query puts every value of a column it does not aggregate in one cell - aggregate it (first, last, count) or group by it."];
  if[0=sh`rows;
    ns,:enlist "0 rows returned - verify date range, symbol spelling, or row filters with a small probe."];
  lq:lower q;
  has:{[s;w] @[{0<count x ss y}[s];w;0b]};
  if[count unbyprior q;
    ns,:enlist "A select or update uses prev, next, deltas, ratios, xprev or differ with no by, so it compares each row with the one beside it across all its rows. If those rows hold more than one entity (sym, account, ...), check a row of one is not compared with another's: an inner select's by does not carry out to an outer one."];
  t:$[99h=type v;$[98h=type key v;0!v;()];98h=type v;v;()];
  if[(count t)>0;
    if[any has[lq] each ("aj[[]";"lj ";"wj[[]";"pj ");
      cs:cols t;
      bad:cs where {[t;c] col:t c; if[0h=type col;:0b]; (sum null col)>0.5*count col}[t] each cs;
      if[count bad;
        ns,:enlist "High null rate (>50%) after join in column(s): ",(", " sv string bad)," - verify join keys, sort order, or column types."]];
    if[(count t)>=2;
      cs:cols t;
      / a computed measure that is exactly 0.0 in every row - a change, a difference - usually means
      / a table joined to itself at the same time. A count of 0 (unmatched, missing) is an answer,
      / so only float columns are flagged
      zeros:cs where {[t;c] col:t c; if[not (type col) in 8 9h;:0b]; (all 0=col)and not any null col}[t] each cs;
      if[count zeros;
        ns,:enlist "Column(s) ",(", " sv string zeros)," are 0.0 in every one of the ",string[count t]," rows. If that is not expected, check the formula, and that the join is not matching a table against itself at the same time."]]];
  :ns;
  };

/ the cells of a result, rows times columns, for keepcells
cellsof:{[v] :$[98h=type v;(count v)*count cols v;99h=type v;$[98h=type key v;(count v)*count cols 0!v;count v];count v];};

export:([script;stmts;named;expand;expandall;qnames;shape;lintresult;unbyprior;didyoumean;tableswith;lev;cellsof]);
