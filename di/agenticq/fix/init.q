/ di.agenticq.fix - a refused query, corrected
/   candidates[cx;q;r] -> ([]code;what;query): corrections of query q for refusal r
/ A refusal of shape - a stray where, an alias shadowed by a name on the server, a column an
/ inner select did not carry out, a partition constraint out of place, exec on a partitioned
/ table - has one meaning-preserving correction, and making it is mechanical. Each transform
/ here takes the refused query's parse tree and gives the corrected one, or nothing when the
/ correction would need a guess. A permission refusal gets none: nothing here suggests a way
/ round a refusal of access (the caller checks kind, and so does candidates).
/ A candidate is only a candidate: the caller validates each as the user, through qsp, before
/ offering it, so an offered fix is always one qsp allows. And a fix must render as q-SQL that
/ parses back to the tree it was made from, or it is dropped - a fix the writer cannot read is
/ no fix.
/ cx is what a transform may need to know: brief, the user's describe (tables, columns,
/ partition columns), and fns, the whitelist used to render a tree as text

tree:use`di.qsp.core.tree;
qsp:use`di.qsp;

/ ------------------------------------------------------------------ trees by path
/ a node is changed where it is, by its path of indices: rebuilding a general list of symbols
/ would collapse it into a symbol vector

at:{[x;p] :$[count p;x . p;x];};
put:{[x;p;v] :$[count p;.[x;p;:;v];v];};

/ the paths to every query node in x, outermost first
querypaths:{[x]
  r:$[tree.isquery x;enlist `long$();()];
  if[0h<>type x;:r];
  :r,raze {[x;i] (enlist i),/:querypaths x i}[x] each til count x;
  };

/ ------------------------------------------------------------------ transforms
/ each: [cx;x;s] -> (what it did;the new tree or text), a list of them where the writer's meaning
/ could be any of several - qsp's validation then keeps those it allows - or () for none. x is
/ the refused tree, s the refusal's subject

/ (constraint without its stray;the stray condition) for a constraint ending in "lit where cond":
/ q reads `sym=`NVDA where f>100` as sym=(`NVDA where f>100)
unstray:{[c]
  if[(0h<>type c)or 3>count c;:()];
  a:last c;
  if[(0h<>type a)or 2<>count a;:()];
  w:a 1;
  if[(0h<>type w)or 2<>count w;:()];
  if[not (first w)~where;:()];
  :(put[c;enlist -1+count c;a 0];w 1);
  };

stray:{[cx;x;s]
  / q binds a where written after a nested select's last constraint to that constraint. The
  / writer meant it for one of the selects the nested one sits in, by table slot: each is a
  / candidate, outermost first - the writer wrote it last - and qsp keeps the ones it allows
  ps:querypaths x;
  i:0;
  while[i<count ps;
    p:ps i;
    n:at[x;p];
    cs:tree.getc n 2;
    j:first where 0<count each unstray each cs;
    if[not null j;
      u:unstray cs j;
      x1:put[x;p;put[n;enlist 2;tree.setc put[cs;enlist j;u 0]]];
      anc:();
      k:p;
      while[$[count k;$[1=last k;tree.isquery at[x;-1_k];0b];0b];k:-1_k;anc,:enlist k];
      if[0=count anc;
        :((("made the where after the last constraint a constraint of its own";
            put[x1;p,2;tree.setc (tree.getc at[x1;p] 2),enlist u 1]));
          ("wrapped the select in an outer select for the trailing where";
            put[x1;p;(tree.selop;at[x1;p];tree.setc enlist u 1;0b;())]))];
      one:1=count anc;
      :{[x1;u;one;a] ($[one;"moved the where after the nested select out to the outer select, and put the nested select in parentheses";
          0=count a;"moved the where after the nested selects out to the outermost select, and put the nested selects in parentheses";
          "moved the where after the nested select out to the select it is in, and put the nested selects in parentheses"];
        put[x1;a,2;tree.setc (tree.getc at[x1;a] 2),enlist u 1])}[x1;u;one] each reverse anc];
    i+:1];
  :();
  };

/ q identifiers in text s, as (start;length) pairs, outside strings and not after a backtick or
/ a dot: what a column name or an alias can be
idents:{[s]
  n:count s;
  r:();
  i:0;
  instr:0b;
  ok:.Q.an,"_";
  while[i<n;
    c:s i;
    $[instr;
      $[c="\\";i+:2;[if[c="\"";instr:0b];i+:1]];
      c="\"";[instr:1b;i+:1];
      (c in .Q.a,.Q.A)and not $[i>0;(s i-1) in ok,"`.";0b];
        [j:i;while[(j<n)and (s j) in ok;j+:1];r,:enlist (i;j-i);i:j];
      i+:1]];
  :r;
  };

/ text s with every identifier o renamed to n
rename:{[s;o;n]
  ids:idents s;
  ids:ids where {[s;o;x] o~s x[0]+til x 1}[s;o] each ids;
  if[0=count ids;:s];
  / from the end, so earlier positions stay put
  :{[n;s;x] ((x 0)#s),n,(sum x)_s}[n]/[s;reverse ids];
  };

/ a name for a column, free in query text q and among the user's columns
freename:{[cx;q;o]
  taken:(@[{tree.aliases parse x};q;`symbol$()]),raze cx[`brief;`tabs;`columns];
  c:`$o,/:("_";"1";"_c";"_col");
  :first c where not c in taken;
  };

shadowed:{[cx;x;s]
  if[0=count s;:()];
  q:cx`text;
  n:freename[cx;q;s];
  if[null n;:()];
  :("renamed the column ",s," to ",string[n],": ",s," is also a name on the server, so it cannot be read back out of the nested select";
    rename[q;s;string n]);
  };

/ a reserved q word used as a column alias (e.g. fills:count sym): rename it to a free name
reservedcol:{[cx;x;s]
  nm:s;
  if[0=count nm;
    rs:$[`reason in key cx;cx`reason;""];
    p:" is a q function" vs rs;
    if[1<count p;nm:last " " vs trim first p]];
  if[0=count nm;:()];
  q:cx`text;
  n:freename[cx;q;nm];
  if[null n;:()];
  :("renamed the reserved column alias ",nm," to ",string[n],": ",nm," is a q keyword/function";
    rename[q;nm;string n]);
  };

/ does query node n project column c? Its select dictionary's keys, or an update's
projects:{[n;c] a:n 4; :$[99h=type a;c in key a;0b];};

/ split an update that computes column c and reads c in a later column of the same update
sameupdate:{[x;c]
  ps:querypaths x;
  i:0;
  while[i<count ps;
    p:ps i;
    n:at[x;p];
    if[(tree.updop~first n)and 99h=type n 4;
      ks:key n 4;
      k:ks?c;
      if[(k<count ks)and (k+1)<count ks;
        later:(k+1)_ks;
        if[any {[e;c] c in tree.namerefs e}[;c] each (n 4) later;
          inner:(tree.updop;n 1;n 2;n 3;((k+1)#ks)#n 4);
          outer:(tree.updop;inner;tree.setc ();n 3;later#n 4);
          :("split the update so ",string[c]," is computed before it is read in the next column";put[x;p;outer])]]];
    i+:1];
  :();
  };

notinscope:{[cx;x;s]
  / s is computed in a nested select or update and lost on the way out, or read in the same update
  / that computes it
  c:`$s;
  su:sameupdate[x;c];
  if[count su;:su];
  / the chain of table slots from the top: paths (), 1, 1 1, ...
  chain:enlist `long$();
  while[tree.isquery at[x;nx:(last chain),1];chain,:enlist nx];
  k:first where {[x;c;p] projects[at[x;p];c]}[x;c] each chain;
  if[null k;:()];
  if[k<2;:()];
  :fill[x;1_k#chain;c];
  };

/ x with column c added to the projection of each select on paths ps that lists its columns and
/ lacks c. An update keeps its input's columns, and select * keeps them all
fill:{[x;ps;c]
  ps:ps where {[x;c;p] n:at[x;p]; $[tree.selop~first n;$[(99h=type n 4)and not ()~n 3;not c in key n 4;0b];0b]}[x;c] each ps;
  if[0=count ps;:()];
  x:{[c;x;p] n:at[x;p]; put[x;p,4;(n 4),(enlist c)!enlist c]}[c]/[x;ps];
  :("added ",string[c]," to the nested select",$[1<count ps;"s";"" ]," between where it is computed and where it is read";x);
  };

/ the partition column of table t, for this user, or `
partcol:{[cx;t] tb:cx[`brief;`tabs]; i:tb[`tbl]?t; :$[i<count tb;tb[i;`partition];`];};

/ is c a constraint bounding column pc on both sides: pc=d, pc in ds, pc within (a;b)?
bounds:{[pc;c] :$[(0h=type c)and 3=count c;$[pc~c 1;any (first c)~/:(=;in;within);0b];0b];};

fullscan:{[cx;x;s]
  / the table's two-sided partition constraint is there, but not first: move it first
  t:`$s;
  pc:partcol[cx;t];
  if[null pc;:()];
  ps:querypaths x;
  ps:ps where {[x;t;p] t~(at[x;p]) 1}[x;t] each ps;
  moved:0b;
  i:0;
  while[i<count ps;
    p:ps i;
    cs:tree.getc at[x;p] 2;
    j:first where bounds[pc] each cs;
    if[(not null j)and j>0;
      cs:(enlist cs j),cs (til count cs) except j;
      x:put[x;p,2;tree.setc cs];
      moved:1b];
    i+:1];
  :$[moved;("moved the constraint on ",string[pc]," to the front of the where clause: q reads the partitions the first constraint selects";x);()];
  };

/ exec, select[n] and a sorted select directly on a partitioned table are nyi in q: read the rows
/ with a plain select first, and apply them to it
nyiwrap:{[cx;x;s]
  ps:querypaths x;
  ps:ps where {[cx;x;p] n:at[x;p]; t:n 1; $[-11h=type t;$[not null partcol[cx;t];(()~n 3)or 5<count n;0b];0b]}[cx;x] each ps;
  if[0=count ps;:()];
  p:first ps;
  n:at[x;p];
  inner:(tree.selop;n 1;n 2;0b;());
  n:put[put[n;enlist 1;inner];enlist 2;tree.setc ()];
  :("read the rows with a plain select first: q does not run exec, select[n] or a sort directly on a partitioned table";put[x;p;n]);
  };

/ x within (a;b), where a and b are columns, written as two comparisons: within takes a pair of
/ values, and q signals type for a pair of columns. It works on the text: the parse tree of
/ "price within bid ask" is an application of bid to ask, which no tree transform can read back
withincols:{[cx;x;s]
  q:cx`text;
  ids:idents q;
  if[3>count ids;:()];
  nm:{[q;x] q x[0]+til x 1}[q] each ids;
  k:where nm~\:"within";
  k:k where (k>0)&(k+2)<count ids;
  if[0=count k;:()];
  / a within b c: only spaces between the four
  gap:{[q;x;y] q (sum x)+til (first y)-sum x}[q];
  k:k where {[ids;gap;k] g:(gap[ids k-1;ids k];gap[ids k;ids k+1];gap[ids k+1;ids k+2]); all (0<count each g)&all each " "=g}[ids;gap] each k;
  cs:raze cx[`brief;`tabs;`columns];
  k:k where {[nm;cs;k] all (`$nm k+-1 1 2) in cs}[nm;cs] each k;
  if[0=count k;:()];
  i:first k;
  a:nm i-1; b:nm i+1; c:nm i+2;
  rep:"((",a,">=",b,")&",a,"<=",c,")";
  :("wrote ",a," within ",b," ",c," as two comparisons: within takes one pair of values, not two columns";
    (ids[i-1;0]#q),rep,(sum ids i+2)_q);
  };

/ ------------------------------------------------------------------ text transforms

/ the depth of brackets before each character of t
depths:{[t] :0,-1_sums (t in "([{")-t in ")]}";};

/ t split at the character c where no bracket is open
topsplit:{[t;c]
  d:depths t;
  i:where (t=c)&d=0;
  if[0=count i;:enlist t];
  p:(0,1+i) cut t;
  :@[p;til count i;-1_];
  };

/ the first position at or after a of w in q, where the bracket depth is b
attop:{[q;d;b;a;w] p:ss[q;w]; p:p where (p>=a)&b=d p; :first p;};

/ a select lists a column its by already gives: q will not parse "select date, x by date from t".
/ The by returns it anyway, so the select's copy is dropped
dupnames:{[cx;x;s]
  q:cx`text;
  ns:" " vs trim last "groups" vs s;
  ns:ns where 0<count each ns;
  if[0=count ns;:()];
  ids:idents q;
  st:ids[;0] where {[q;x] "select"~q x[0]+til x 1}[q] each ids;
  r:q;
  changed:0b;
  / from the last select back, so earlier positions stay put
  k:reverse st;
  i:0;
  while[i<count k;
    a:6+k i;
    / select[n]: the columns start after the bracket
    if["["=r a;a:a+1+first ss[a _ r;"]"]];
    d:depths r;
    b:d a;
    fr:attop[r;d;b;a;" from "];
    by:attop[r;d;b;a;" by "];
    if[(not null by)and(not null fr)and by<fr;
      cs:topsplit[r a+til by-a;","];
      bys:{first ":" vs trim x} each topsplit[r (by+4)+til fr-by+4;","];
      keep:cs where not (trim each cs) in ns inter bys;
      if[(count keep)<count cs;
        r:(a#r),$[count keep;" ",", " sv trim each keep;""],by _ r;
        changed:1b]];
    i+:1];
  if[not changed;:()];
  :("dropped ",(", " sv ns)," from the select: the by already returns ",$[1=count ns;"it";"them"];r);
  };

/ select[n;>;c]: the sort is written >c, one item, not a separate one
sortsemi:{[cx;x;s]
  q:cx`text;
  / not ss[q;"select["]: ss reads [ as the start of a character class
  st:ss[q;"select"];
  st:st where "["=q st+6;
  if[0=count st;:()];
  r2:{[r;a]
    e:a+7+first ss[(a+7)_r;"]"];
    ps:";" vs r (a+7)+til e-a+7;
    if[3<>count ps;:r];
    if[not any (trim ps 1)~/:(enlist ">";enlist "<");:r];
    :((a+7)#r),(trim ps 0),";",(trim ps 1),(trim ps 2),e _ r}/[q;reverse st];
  if[r2~q;:()];
  :("wrote the sort as one item: select[n;>col], not select[n;>;col]";r2);
  };

/ SQL-style "select cols from tbl [where ...] by grp": in q, by goes before from, and any
/ column already in by must be dropped from select
byafterfrom:{[cx;x;s]
  q:cx`text;
  ids:idents q;
  st:ids[;0] where {[q;x] "select"~q x[0]+til x 1}[q] each ids;
  if[0=count st;:()];
  r:q;
  changed:0b;
  k:reverse st;
  i:0;
  while[i<count k;
    a:6+k i;
    if[(a<count r)and "["=r a;a:a+1+first ss[a _ r;"]"]];
    d:depths r;
    b:d a;
    fr:attop[r;d;b;a;" from "];
    by0:attop[r;d;b;a;" by "];
    / only rewrite when there is a "from", no "by" before it, and a "by" after it at the same depth
    if[(not null fr)and(null by0)or by0>fr;
      by1:attop[r;d;b;fr+6;" by "];
      if[not null by1;
        / find end of the by clause at depth b: end of string, or closing bracket / semicolon
        en:count r;
        j:by1+4;
        while[j<count r;
          if[(d j)<b;en:j;j:count r];
          if[(j<count r)and(d j)=b;if[(r j) in ");]";en:j;j:count r]];
          j+:1];
        grp:trim r (by1+4)+til en-(by1+4);
        if[count grp;
          selpart:r a+til fr-a;
          cs:topsplit[selpart;","];
          bys:{first ":" vs trim x} each topsplit[grp;","];
          keep:cs where not (trim each cs) in bys;
          newbody:(a#r),$[count keep;" ",", " sv trim each keep;""]," by ",grp,(fr _ by1#r),(en _ r);
          r:newbody;
          changed:1b]]];
    i+:1];
  if[not changed;:()];
  :("moved the SQL-style 'by' clause before 'from' (q syntax is select ... by ... from ...)";r);
  };

/ code -> list of (transform; does it give text rather than a tree)
transforms:(`symbol$())!();
transforms[`nesting.stray]:enlist (stray;0b);
transforms[`nesting.by]:enlist (byafterfrom;1b);
transforms[`columns.shadowed]:enlist (shadowed;1b);
transforms[`columns.reserved]:enlist (reservedcol;1b);
transforms[`columns.notinscope]:enlist (notinscope;0b);
transforms[`partition.fullscan]:enlist (fullscan;0b);
transforms[`q.nyi]:enlist (nyiwrap;0b);
transforms[`q.type]:enlist (withincols;1b);
transforms[`language.invalid]:((dupnames;1b);(byafterfrom;1b));
transforms[`language.head]:enlist (sortsemi;1b);

/ the kinds a fix may answer: never a refusal of access
fixable:`shape`limit`runtime;

/ tree x as q-SQL text, or "" when it does not render as text that parses back to it
render:{[fns;x]
  t:@[qsp.totext[fns];x;{""}];
  if[0=count t;:""];
  if[t[0] in "(";:""];
  :$[(@[parse;t;{`fail}])~x;t;""];
  };

candidates:{[cx;q;r]
  / corrections of query text q for refusal r (code, kind, subject), as ([]code;what;query)
  e:([]code:`symbol$();what:();query:());
  if[not r[`kind] in fixable;:e];
  c:r`code;
  if[not c in key transforms;:e];
  fs:transforms c;
  x:@[parse;q;{`fail}];
  cx[`text]:q;
  cx[`reason]:$[`reason in key r;r`reason;""];
  rows:raze {[cx;q;x;c;s;f]
    if[(`fail~x)and not f 1;:()];
    o:@[{[f;cx;x;s] (f 0)[cx;x;s]}[f;cx;x];s;{()}];
    if[0=count o;:()];
    if[10h=type first o;o:enlist o];
    t:{[f;cx;x] $[f 1;x;render[cx`fns;x]]}[f;cx] each o[;1];
    k:where (0<count each t)and not t~\:q;
    if[0=count k;:()];
    :([]code:(count k)#c;what:o[k;0];query:t k)}[cx;q;x;c;r`subject] each fs;
  if[0=count rows;:e];
  / the same text from two placements is one fix
  :rows where (til count rows)=(rows`query)?rows`query;
  };

export:([candidates;transforms;fixable;rename;idents;render]);
