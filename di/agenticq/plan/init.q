/ di.agenticq.plan - whether a question can be answered from what a user can see, before any q
/   verdicts[br;needs]        each need - a table, its columns, dates, symbols - ok, notgranted,
/                             outsidedates, filtered or nodata, against the user's brief br
/   termsfor[br;needs;q]      the business terms that fit, for question q
/   searchterms[br;opts]      terms by name, keyword (IDF-scored across every field), table, or all
/   basequery[br;needs]       a select reading what needs names, for qsp's estimate
/   qdates[q]                 the dates (YYYY.MM.DD) a text names
/ Everything here is a function of the brief qsp gave: it reads nothing, and decides nothing qsp
/ would not. A verdict tells an agent what it cannot see before it writes q that would be refused

/ the verdicts for needs, given brief br
verdicts:{[br;needs]
  tb:br`tabs;
  sh:br`shape;
  ts:$[`tables in key needs;needs`tables;()!()];
  if[not 99h=type ts;ts:(`symbol$(),ts)!(count (),ts)#enlist `symbol$()];
  ds:$[`dates in key needs;(),needs`dates;()];
  ys:$[`syms in key needs;`symbol$(),needs`syms;`symbol$()];
  r:();
  {[tb;sh;ds;ys;t;cs]
    i:tb[`tbl]?t;
    if[i=count tb;:enlist `need`verdict`detail!(t;`notgranted;"no table ",string[t]," that this user can read")];
    row:tb i;
    o:();
    miss:(`symbol$(),cs) except row`columns;
    o,:{[t;c] `need`verdict`detail!(` sv t,c;`notgranted;"no column ",string[c]," of ",string[t]," that this user can read")}[t] each miss;
    / brief says "all rows" for a table with no row filter
    if[(count row`rows)and not "all rows"~row`rows;o,:enlist `need`verdict`detail!(t;`filtered;"rows are filtered for this user: ",row`rows)];
    pc:row`partition;
    if[(not null pc)and(count ds)and `dates in key sh t;
      d:sh[t;`dates];
      / bounds this process does not know - a qsp with no partitions - say nothing
      if[not all -14h=type each d`first`last;d:`first`last!(-0W;0W)];
      lo:min ds; hi:max ds;
      if[(lo<d`first)or hi>d`last;
        o,:enlist `need`verdict`detail!(` sv t,pc;`outsidedates;"this user can see ",string[t]," from ",string[d`first]," to ",string[d`last],
          ", not ",$[lo=hi;string lo;string[lo]," to ",string hi])]];
    if[count ys;
      v:$[`values in key sh t;sh[t;`values];()!()];
      if[`sym in key v;
        no:ys except v`sym;
        if[count no;o,:enlist `need`verdict`detail!(` sv t,`sym;`nodata;"no rows for ",(", " sv string no)," that this user can see in ",string t)]]];
    if[0=count o;o:enlist `need`verdict`detail!(t;`ok;"")];
    :o}[tb;sh;ds;ys]'[key ts;value ts]
  };

/ top matching terms for plan: IDF-scored against current question keywords + table overlap,
/ returning full definitions (including formula, q, caveat) for top matches so plan saves a round-trip
termsfor:{[br;needs;q]
  t:br`terms;
  if[0=count t;:t];
  ts:$[`tables in key needs;$[99h=type needs`tables;key needs`tables;`symbol$(),needs`tables];`symbol$()];
  r:$[count q;searchterms[br;`q`tables`limit!(q;ts;3)];
    [n:{[ts;x] count ts inter x}[ts] each t`tables; i:idesc n; i:3 sublist i where (n i)>0; t i]];
  :r;
  };

/ search or fetch business terms on demand: exact names, IDF-weighted keyword search (q) across all
/ fields (including q examples and params), tables, or all:1b to pull the full glossary.
/ Returns relevance score (0..1) and matched keywords when searching by q.
searchterms:{[br;opts]
  t:br`terms;
  if[0=count t;:t];
  cs:cols t;
  getall:$[`all in key opts;1b~`boolean$opts`all;0b];
  if[getall;:t];
  nms:$[`names in key opts;`symbol$(),opts`names;`symbol$()];
  q:$[`q in key opts;opts`q;""];
  if[-11h=type q;q:string q];
  ts:$[`tables in key opts;`symbol$(),opts`tables;`symbol$()];
  lim:$[`limit in key opts;`long$opts`limit;6];
  if[lim<=0;lim:6];
  if[(0=count nms)and(0=count q)and 0=count ts;
    keep:(`term`meaning`tables`params) inter cs;
    :$[count keep;keep#t;t]];
  if[count nms;
    r:t where (t`term) in nms;
    if[(0=count q)and 0=count ts;:r]];
  s:lower ssr[ssr[ssr[ssr[ssr[q;"_";" "];"-";" "];",";" "];"?";" "];".";" "];
  ws:distinct " " vs s;
  stop:("the";"and";"for";"with";"from";"that";"this";"what";"which";"were";"have";"into";"over";"than";"when";"each";"more";"most";"show";"give";"tell";"compare";"across");
  ws:ws where (2<count each ws)and not ws in stop;
  strl:{$[10h=type x;lower x;-11h=type x;lower string x;""]};
  hit:{[s;w] @[{0<count x ss y}[s];w;0b]};
  / per-row searchable text blobs across ALL fields (including q examples and params) for IDF weighting
  docs:{[strl;row]
    " " sv (strl row`term;$[`meaning in key row;strl row`meaning;""];$[`formula in key row;strl row`formula;""];
      $[`q in key row;strl row`q;""];$[`caveat in key row;strl row`caveat;""];$[`params in key row;strl row`params;""])}[strl] each t;
  nt:count t;
  idfs:$[count ws;{[docs;hit;nt;w] log (1f+nt)%1f+sum hit[;w] each docs}[docs;hit;nt] each ws;`float$()];
  res:{[strl;hit;ws;idfs;ts;nms;row]
    nm:strl row`term;
    mn:$[`meaning in key row;strl row`meaning;""];
    fm:$[`formula in key row;strl row`formula;""];
    qe:$[`q in key row;strl row`q;""];
    cv:$[`caveat in key row;strl row`caveat;""];
    pr:$[`params in key row;strl row`params;""];
    tb:$[`tables in key row;`symbol$(),row`tables;`symbol$()];
    tbs:lower " " sv string tb;
    v:$[(row`term) in nms;100f;0f];
    if[count ts;v+:1.5*count ts inter tb];
    ms:();
    if[count ws;
      fs:(nm;mn;fm;qe;cv;pr;tbs);
      wh:{[fs;hit;w;idf]
        pts:(20*(fs 0)~w)+(10*hit[fs 0;w])+(4*hit[fs 1;w])+(3*hit[fs 2;w])+(2*hit[fs 3;w])+(2*hit[fs 4;w])+(hit[fs 5;w])+hit[fs 6;w];
        (idf*pts;pts>0)}[fs;hit]'[ws;idfs];
      v+:sum wh[;0];
      ms:ws where wh[;1]];
    (v;", " sv ms)}[strl;hit;ws;idfs;ts;nms] each t;
  sc:res[;0];
  mt:res[;1];
  mx:max sc;
  if[mx<=0f;:0#t];
  thr:$[count nms;0f;0.35*mx];
  idx:idesc sc;
  idx:idx where (sc idx)>=(thr|1e-9);
  idx:lim sublist idx;
  out:t idx;
  if[count ws;
    scs:0.01*floor 0.5+100*(sc idx)%mx;
    mts:mt idx;
    out:update score:scs, matched:mts from out];
  :out;
  };

/ a base select reading what needs names, for estimate: one table, its columns, the dates
basequery:{[br;needs]
  ts:$[`tables in key needs;needs`tables;()!()];
  if[not 99h=type ts;:""];
  if[1<>count ts;:""];
  t:first key ts;
  i:br[`tabs;`tbl]?t;
  if[i=count br`tabs;:""];
  pc:br[`tabs;i;`partition];
  ds:$[`dates in key needs;(),needs`dates;()];
  if[(not null pc)and 0=count ds;:""];
  cs:(`symbol$(),first value ts) inter br[`tabs;i;`columns];
  w:$[null pc;();enlist string[pc]," within ",(-3!min ds)," ",-3!max ds];
  ys:$[`syms in key needs;`symbol$(),needs`syms;`symbol$()];
  if[count ys;if[`sym in br[`tabs;i;`columns];w,:enlist "sym in ",$[1=count ys;"enlist ",-3!first ys;-3!ys]]];
  :"select ",(", " sv string cs)," from ",string[t],$[count w;" where ",", " sv w;""];
  };

/ extract YYYY.MM.DD dates from a q string, for session scope tracking
qdates:{[q]
  if[not 10h=type q;:`date$()];
  i:q ss "[0-9][0-9][0-9][0-9].[0-9][0-9].[0-9][0-9]";
  if[0=count i;:`date$()];
  ds:"D"$(q@/:i+\:til 10);
  :asc distinct ds where not null ds;
  };

export:([verdicts;termsfor;searchterms;basequery;qdates]);
