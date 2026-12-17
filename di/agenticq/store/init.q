/ di.agenticq.store - sessions, turns, queries and the rest, kept across restarts
/   open[dir;retention]   read the journal in dir, keep what is within retention, append from now
/   add[t;row]            add a row to table t, in memory and in the journal
/   change[t;k;d]         set the columns of dictionary d on the row of t whose key is k
/   rows t                table t
/   fetch[t;k]            the row of keyed table t whose key is k (an empty dictionary for none)
/ Everything is held in memory and appended to one journal file, dir/agenticq.log, as (table;row)
/ - q's own log format, written through a handle and read back with get. A journal needs no symbol
/ enumeration: splayed tables would enumerate against the root sym, which in an HDB process
/ belongs to the database. sessions and turns are keyed: a changed row is journalled again, and
/ the later entry replaces the earlier when the journal is read. open drops what is past its
/ table's retention and rewrites the journal with the rest, so it holds what is kept and no more.
/ The store holds questions and receipt ids, and - in messages, the chat as the browser sent it -
/ tool results with up to rowcap rows of each query's result. Results themselves are qsp's, and the
/ user's workspace's

lg:use`..logs;

schemas:(`symbol$())!();
schemas[`sessions]:([]id:`guid$();user:`symbol$();client:`symbol$();model:`symbol$();opened:`timestamp$();closed:`timestamp$();title:());
schemas[`messages]:([]time:`timestamp$();session:`guid$();turn:`long$();role:`symbol$();content:());
schemas[`turns]:([]session:`guid$();turn:`long$();user:`symbol$();question:();asked:`timestamp$();answered:`timestamp$());
/ queries: status is ok, refused or error, or plan for a call to plan (text is what it was asked);
/ offered is how many fixes came back, offer1 the first; nfix how many were applied to reach it
schemas[`queries]:([]time:`timestamp$();session:`guid$();turn:`long$();user:`symbol$();text:();hash:();status:`symbol$();code:`symbol$();kind:`symbol$();subject:();receipt:`guid$();offered:`long$();offer1:();nfix:`long$();fixof:();fixes:());
schemas[`files]:([]time:`timestamp$();session:`guid$();user:`symbol$();action:`symbol$();path:();receipt:`guid$());
schemas[`checks]:([]time:`timestamp$();session:`guid$();turn:`long$();text:();verdict:`symbol$();receipt:`guid$();val:`float$());
schemas[`usage]:([]time:`timestamp$();session:`guid$();user:`symbol$();model:`symbol$();tokensin:`long$();tokensout:`long$();ms:`long$());
schemas[`alerts]:([]time:`timestamp$();user:`symbol$();session:`guid$();signal:`symbol$();detail:());

tnames:key schemas;

/ the key of each keyed table
keyed:`sessions`turns!(enlist`id;`session`turn);

/ the time column each table's retention is measured on
timecol:tnames!`opened`time`asked`time`time`time`time`time;

/ the columns rows are looked up by, grouped (g#) so a lookup reads only its rows: a session's
/ turns, messages, queries, files and checks, a user's usage
grouped:`turns`messages`queries`files`checks`usage!`session`session`session`session`session`user;
withattrs:{[t;x] :$[t in key grouped;@[x;grouped t;`g#];x];};

/ keyed tables' rows by key: a guid (the key itself, or the md5 of a composite one) -> row index,
/ hashed (u#), so finding a row to change reads one entry, not the table. Seeded with a null entry:
/ dictionaries alike would collapse into a table
ix:(1#`)!enlist(::);
kid:{[t;k] :$[1=count kc:keyed t;first k;0x0 sv md5 "c"$-8!k];};
reindex:{[t] if[t in key keyed;.z.m.ix[t]:(`u#kid[t] each flip data[t] keyed t)!til count data t];};

data:schemas;
dir:`;
h:0Ni;

/ the null row of table t: every column empty of its type, "" for a string column
nullrow:{[t] s:schemas t; :(cols s)!{$[0h=type x;"";first x]} each value flip s;};

row:{[t;r]
  / r - a dictionary of some of t's columns - as a full row of t, each column of its type
  n:nullrow t;
  k:(key r) inter key n;
  r:k#r;
  / a string column given a symbol or an atom is made a string
  sc:k where 0h=type each schemas[t] k;
  r:@[r;sc;{$[10h=type x;x;-11h=type x;string x;-3!x]}];
  :n,r;
  };

journal:{[d] :` sv (hsym d),`agenticq.log;};

/ keep row r of table t in memory: appended, or replacing the row with the same key. Appending keeps
/ the columns' attributes; a row is replaced column by column, which keeps them too
keep:{[t;r]
  if[not t in key keyed;.z.m.data[t]:data[t],enlist r;:()];
  k:kid[t;r keyed t];
  i:ix[t] k;
  if[not null i;.z.m.data[t]:@[data t;cols data t;{[i;c;v] @[c;i;:;v]}[i];value r];:()];
  .z.m.ix[t;k]:count data t;
  .z.m.data[t]:data[t],enlist r;
  };

open:{[d;ret]
  / read the journal in directory d, keep each table's rows within its retention - ret is a
  / dictionary of table -> timespan; a table not in it is kept forever - and append from now on
  close[];
  .z.m.dir:d;
  .z.m.data:schemas;
  reindex each key keyed;
  if[()~key hsym d;system"mkdir -p ",1_string hsym d];
  f:journal d;
  es:readjournal f;
  {[e] if[2=count e;if[(e 0) in tnames;keep[e 0;row[e 0;e 1]]]]} each es;
  ret:(tnames!(count tnames)#0Wn),ret;
  {[ret;t] c:timecol t; if[0Wn>ret t;.z.m.data[t]:data[t] where (data[t;c])>.z.p-ret t]}[ret] each tnames;
  {[t] .z.m.data[t]:withattrs[t;data t]; reindex t} each tnames;
  writejournal[f;raze {[t] {[t;r] (t;r)}[t] each data t} each tnames];
  .z.m.h:hopen f;
  :sum count each data;
  };

/ the entries of journal f, or none. A journal is a q log file - an empty list, each entry appended
/ through a handle - and only one that -11! finds whole is read. One that is not - cut short by a
/ crash, or written by agenticq before 0.1.0 with set, which in KDB-X writes a general list in a
/ mapped format of its own (f#, f##) that appending then corrupts - is moved aside, not read:
/ reading it can bring q down
readjournal:{[f]
  if[()~key f;:()];
  side:{[f;x] not ()~key hsym `$(1_string f),x}[f] each ("#";"##");
  ok:$[any side;0b;@[{-7h=type -11!(-2;x)};f;0b]];
  if[ok;:@[get;f;{[f;e] aside[f;e];()}f]];
  aside[f;"not a whole q log file"];
  :();
  };

aside:{[f;why]
  p:1_string f;
  s:string `long$.z.p;
  lg.ev[`warn;`journal.aside;`journal`why`movedto!(p;why;p,".",s)];
  {[p;s;x] if[not ()~key hsym`$p,x;system"mv '",p,x,"' '",p,".",s,x,"'"]}[p;s] each ("";"#";"##");
  };

/ write journal f afresh with entries es: as a log file, in a new file that then replaces f, so a
/ crash part way leaves the old one whole
writejournal:{[f;es]
  p:1_string f;
  n:hsym`$p,".new";
  .[n;();:;()];
  w:hopen n;
  {[w;e] w enlist e}[w] each es;
  hclose w;
  system"mv '",p,".new' '",p,"'";
  {[p;x] if[not ()~key hsym`$p,x;hdel hsym`$p,x]}[p] each ("#";"##");
  };

add:{[t;r]
  / add row r - a dictionary of some of t's columns - to table t, in memory and in the journal
  if[not t in tnames;'"agenticq: no store table ",string t];
  r:row[t;r];
  / its time, when the caller gave none
  if[null r c:timecol t;r[c]:.z.p];
  keep[t;r];
  if[not null h;h enlist (t;r)];
  :r;
  };

change:{[t;k;d]
  / set the columns in d on the row of keyed table t whose key is k (a value for a one-column
  / key, a list for more), and journal the row as it now is
  kc:keyed t;
  k:$[1=count kc;enlist k;k];
  i:ix[t] kid[t;k];
  if[null i;:()];
  r:(data t) i;
  r:row[t;r,d];
  keep[t;r];
  if[not null h;h enlist (t;r)];
  :r;
  };

rows:{[t] :data t;};
/ the row of keyed table t whose key is k, or an empty dictionary: found by the index
get1:{[t;k] kc:keyed t; k:$[1=count kc;enlist k;k]; i:ix[t] kid[t;k]; :$[null i;()!();(data t) i];};

close:{[] if[not null h;@[hclose;h;{}]]; .z.m.h:0Ni;};

export:([open;add;change;rows;fetch:get1;close;tnames;schemas;row]);
