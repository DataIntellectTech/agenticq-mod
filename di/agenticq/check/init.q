/ di.agenticq.check - is every number in an answer in a result it cites?
/   numbers[text]          the numbers in text, as ([]text;pos;val;dp;unit)
/   values[v]              the numeric values of result v
/   verdicts[nums;vals]    each number matched, derived or unsupported; vals is receipt -> values
/ An agent's answer is prose. A reviewer cannot tell a figure computed from a result from one
/ remembered, rounded wrongly, or invented. check reads the numbers out of an answer and looks for
/ each in the results of the receipts the answer cites:
/   matched      a value of a result, at the precision the answer printed it - 1.97 for 1.971297 -
/                or scaled: a fraction as a percentage or in basis points, thousands as k
/   derived      one step of arithmetic on two values - a sum, difference, ratio or product
/   unsupported  neither
/ A bound - more than 100,000, under 5% - is derived when a value is past it.
/ A sum or difference may take its two values from two results: a figure over two days that were
/ queried separately is derived from both.
/ A duration - 18 hours 51 minutes, 18.9 hours, 2 days - matches a timespan in a result, or a
/ duration in another unit: a timespan gives its total hours and minutes, and its hours and minutes
/ as a clock shows them.
/ Dates (2026.10.08, 24 Nov 2026), times, versions and the digits in names (A7, gpt-5.4) are not
/ numbers an answer asserts,
/ and are left out. check verifies numbers, not reasoning: a right number in a wrong argument
/ passes

/ ------------------------------------------------------------------ the numbers in text

units:([]words:(enlist"%";"percent";"bps";"bp";"basis points";enlist"k";"thousand";enlist"m";"mn";"million";"bn";"billion";
    "hours";"hour";"hrs";"hr";"minutes";"minute";"mins";"min";"seconds";"second";"secs";"days";"day");
  unit:`pct`pct`bps`bps`bps`k`k`m`m`m`bn`bn,`hrs`hrs`hrs`hrs`mins`mins`mins`mins`secs`secs`secs`days`days);
scale:`none`pct`bps`k`m`bn`hrs`mins`secs`days!1 1 1 1e3 1e6 1e9 1 1 1 1;
/ a duration may be held in another unit than the answer says it in: 18.9 hours is 1,131 minutes.
/ Each unit in hours
hours:`hrs`mins`secs`days!(1f;1%60;1%3600;24f);

isdigit:{[c] :c in .Q.n;};

/ month names, as prose writes them: 24 Nov 2026, Nov 24, 2026, 24-25 November. Capitalised, so the
/ verb may is not a month
months:("Jan";"Feb";"Mar";"Apr";"May";"Jun";"Jul";"Aug";"Sep";"Sept";"Oct";"Nov";"Dec";
  "January";"February";"March";"April";"June";"July";"August";"September";"October";"November";"December");
/ a range's dash: the hyphen, and the en and em dashes' UTF-8 bytes
dashes:"-\342\200\223\224";
wordat:{[s;i] n:count s; j:i; while[(j<n)and (s j) in .Q.a,.Q.A;j+:1]; :i _ j#s;};
wordbefore:{[s;i] j:i; while[(j>0)and (s j-1) in .Q.a,.Q.A;j-:1]; :j _ i#s;};
ismonth:{[w] :any months~\:w;};
/ is the number from st to j a constant of a formula written out - 100 × (close / prev close - 1),
/ (a - b) / b × 10,000 - rather than a figure? Its nearest neighbour, past any spaces, is ×, ÷, *
/ or /, or a - or + that has spaces on both sides
ops:("\303\227";"\303\267";enlist"*";enlist"/");
informula:{[s;st;j]
  n:count s;
  a:j; while[(a<n)and " "=s a;a+:1];
  b:st; while[(b>0)and " "=s b-1;b-:1];
  if[any {[s;a;o] o~(count o)#a _ s}[s;a] each ops;:1b];
  if[any {[s;b;o] o~(neg count o)#b#s}[s;b] each ops;:1b];
  / a spaced minus or plus: the formula's own arithmetic, not a signed figure
  if[(a<n-1)and(s[a] in "+-")and(a>j)and " "=s a+1;:1b];
  if[(b>1)and(s[b-1] in "+-")and(b<st)and " "=s b-2;:1b];
  :0b;
  };
/ a bound, not a value: more than 100,000 is true of 106,942. The words before a number that make it
/ one, as gt (the value is at least it) or lt (at most)
bounds:([]words:("more than";"over";"above";"at least";"exceeds";"exceeded";"exceeding";"greater than";"in excess of";
    "less than";"fewer than";"under";"below";"at most";"up to");
  bound:`gt`gt`gt`gt`gt`gt`gt`gt`gt`lt`lt`lt`lt`lt`lt);
/ the bound the words just before position st make of the number there, or `none
boundat:{[s;st]
  p:lower (0|st-20)_st#s;
  while[(count p)and (last p) in " $";p:-1_p];
  k:0;
  while[k<count bounds;
    w:bounds[k;`words];
    if[w~(neg count w)#p;
      if[not $[(count p)>count w;(p (count p)-1+count w) in .Q.a;0b];:bounds[k;`bound]]];
    k+:1];
  :`none;
  };
/ the words that join days in a range or list: 5 and 8 October, 5 to 8 Oct, 5, 6 or 7 Nov
joins:("and";"to";"through";"or";"until";"till");
/ from k, past one join - a dash, a comma, an ampersand, or a joining word - and the day after it:
/ where that day ends, or k when there is none. A day is one or two digits, with st, nd, rd or th
nextday:{[s;k]
  n:count s;
  m:k; while[(m<n)and " "=s m;m+:1];
  a:m;
  while[(m<n)and (s m) in dashes,",&";m+:1];
  if[m=a;w:wordat[s;m];if[any w~/:joins;m+:count w]];
  if[m=a;:k];
  while[(m<n)and " "=s m;m+:1];
  d:m; while[(m<n)and isdigit s m;m+:1];
  if[not (m-d) in 1 2;:k];
  if[any (lower s m+0 1)~/:("st";"nd";"rd";"th");m+:2];
  :m;
  };
/ ...and back from k, past one join and the day before it: where that day starts, or k
prevday:{[s;k]
  m:k; while[(m>0)and " "=s m-1;m-:1];
  a:m;
  while[(m>0)and (s m-1) in dashes,",&";m-:1];
  if[m=a;w:wordbefore[s;m];if[any w~/:joins;m-:count w]];
  if[m=a;:k];
  while[(m>0)and " "=s m-1;m-:1];
  d:m; while[(m>0)and isdigit s m-1;m-:1];
  :$[(d-m) in 1 2;m;k];
  };
/ is the number from st to j part of a date written in words: a month after it - 24 Nov, the 24 of
/ 24-25 Nov, the 5 of 5 and 8 October - or before it - Nov 2026, Nov 24, 2026, the 8 of October 5 and 8
nearmonth:{[s;st;j]
  n:count s;
  day:((j-st) in 1 2)and all isdigit s st+til j-st;
  k:j;
  if[day;r:0;while[(r<4)and k<>m:nextday[s;k];k:m;r+:1]];
  while[(k<n)and " "=s k;k+:1];
  if[ismonth wordat[s;k];:1b];
  if[day;
    k:st;r:0;while[(r<4)and k<>m:prevday[s;k];k:m;r+:1];
    if[k<st;while[(k>0)and " "=s k-1;k-:1];if[ismonth wordbefore[s;k];:1b]]];
  k:st;
  while[(k>0)and " "=s k-1;k-:1];
  if[(k>1)and ","=s k-1;
    m:k-1;
    while[(m>0)and isdigit s m-1;m-:1];
    if[(m<k-1)and(k-1)<=m+2;k:m;while[(k>0)and " "=s k-1;k-:1]]];
  :ismonth wordbefore[s;k];
  };

/ text s with each guid (receipt id), ISO date (YYYY-MM-DD), and inline code formula span blanked
blankids:{[s]
  hx:"0123456789abcdefABCDEF";
  i:0;
  n:count s;
  while[i<=n-36;
    w:s i+til 36;
    if[(all (w 8 13 18 23)="-")and all (w (til 36) except 8 13 18 23) in hx;s:@[s;i+til 36;:;" "];i+:35];
    i+:1];
  i:0;
  while[i<=n-10;
    w:s i+til 10;
    if[(all (w 4 7)="-")and(all (w 0 1 2 3 5 6 8 9) in .Q.n)and(not $[i>0;(s i-1) in .Q.n;0b])and not $[(i+10)<n;(s i+10) in .Q.n;0b];
      s:@[s;i+til 10;:;" "];i+:9];
    i+:1];
  / blank inline backtick code spans that contain formula operators (e.g. `(a-b)/b*10,000`)
  i:0;
  while[i<n;
    if["`"=s i;
      j:i+1;
      while[(j<n)and not "`"=s j;j+:1];
      if[(j<n)and "`"=s j;
        span:s (i+1)+til j-i+1;
        if[any span in "+*%/(=";s:@[s;i+til 1+j-i;:;" "]];
        i:j]];
    i+:1];
  :s;
  };

numbers:{[s]
  / every number in text s: its text, where it starts, its value, decimal places and unit
  s:blankids s;
  n:count s;
  r:();
  i:0;
  while[i<n;
    st:i;
    c:s i;
    isneg:0b;
    / a minus, unless it follows a digit (5-10) or a letter (gpt-5): then a hyphen
    if[(c="-")and(i+1)<n;if[isdigit s i+1;if[not $[st>0;(s st-1) in .Q.n,.Q.a,.Q.A,"_";0b];isneg:1b;i+:1;c:s i]]];
    $[not isdigit c;
      i:st+1;
      [pc:$[st>0;s st-1;" "];
        j:i;
        go:1b;
        while[go and j<n;
          ch:s j;
          $[isdigit ch;j+:1;
            ch=".";j+:1;
            / a comma is a thousands separator only before exactly three digits
            ch=",";$[(all isdigit s j+1+til 3)and not isdigit s j+4;j+:1;go:0b];
            go:0b]];
        / trailing punctuation belongs to the sentence
        while[(j>i)and (s j-1) in ".,";j-:1];
        t:i _ j#s;
        nx:$[j<n;s j;" "];
        / a date, a time or a version - 2026.10.08, 10:30, 1.2.3 - or a number in a word or
        / an identifier - A7, gpt-5.4 - is not a number the answer asserts
        isdt:(1<sum t=".")or(nx in ":/")or(pc in ":./")or nearmonth[s;st;j]or informula[s;st;j];
        / after a hyphen, a word if a letter comes before it (gpt-5), a range if a digit (5-10);
        / before a hyphen + letter (1-minute, 5-level, 30-day), a window/unit descriptor, not a data claim
        inword:(pc in .Q.a,.Q.A,"_")or(nx in .Q.a,.Q.A,"_")or
          $[(pc="-")and st>1;(s st-2) in .Q.a,.Q.A,"_";0b] or
          $[(nx="-")and (j+1)<n;(s j+1) in .Q.a,.Q.A;0b];
        rest:ltrim lower s j+til 0|14&n-j;
        u:`none;
        k:0;
        while[k<count units;
          w:units[k;`words];
          if[w~(count w)#rest;
            af:$[(count w)<count rest;rest count w;" "];
            if[not af in .Q.a;u:units[k;`unit];k:count units]];
          k+:1];
        / a unit straight after the digits - 8.4k, 5bn - is not a word
        if[(not u=`none)and not nx=" ";inword:pc in .Q.a,.Q.A,"_"];
        if[not inword or isdt;
          dp:$["." in t;(count t)-1+t?".";0];
          v:"F"$t except ",";
          if[isneg;v:neg v];
          r,:enlist `text`pos`val`dp`unit`bound`fall!(s st+til j-st;st;v;dp;u;boundat[s;st];(v>0)and nearfall[s;st;j])];
        i:j|st+1]]];
  :$[count r;r;([]text:();pos:`long$();val:`float$();dp:`long$();unit:`symbol$();bound:`symbol$();fall:`boolean$())];
  };

/ words that say a figure is a fall: "fell 12.12%", "a 12.12% decline" state a -12.12 as 12.12
falls:("fell";"fall";"falls";"falling";"drop";"drops";"dropped";"dropping";"decline";"declined";"declines";
  "declining";"down";"lost";"lose";"loses";"losing";"loss";"losses";"lower";"slid";"slide";"slides";"sliding";
  "slump";"slumped";"plunge";"plunged";"plunges";"plunging";"sank";"sink";"sinks";"tumble";"tumbled";"tumbles";"negative");
/ is a falling word next to the number from st to j: one of the two words just before it - fell
/ 12.12%, fell by 12.12% - or the three just after - 12.12% decline, 12.12 percent lower? Only words
/ with nothing but spaces, $ or % between them count, so a fall in another clause does not
nearfall:{[s;st;j]
  n:count s;
  w:();
  k:st;r:0;
  while[r<2;
    while[(k>0)and (s k-1) in " $";k-:1];
    if[not (k>0)and (s k-1) in .Q.a,.Q.A;r:2];
    if[r<2;x:wordbefore[s;k];w,:enlist lower x;k-:count x;r+:1]];
  k:j;r:0;
  while[r<3;
    while[(k<n)and (s k) in " %";k+:1];
    if[not (k<n)and (s k) in .Q.a,.Q.A;r:3];
    if[r<3;x:wordat[s;k];w,:enlist lower x;k+:count x;r+:1]];
  :any (`$w) in `$falls;
  };

/ ------------------------------------------------------------------ the values of a result

values1:{[v]
  / every numeric value of result v, as floats: a table's numeric columns, a dictionary's values,
  / a list's items, an atom. Temporal values are not numbers an answer quotes as such - but a
  / timespan is a duration, and its hours and minutes are
  t:type v;
  if[(abs t)=16h;
    x:`float$(),v; x:x where not null x;
    / in hours and minutes: a duration said in seconds or days is converted to these to match (near)
    :raze (x%3.6e12;x%6e10;floor x%3.6e12;(floor x%6e10) mod 60)];
  if[t=98h;:raze .z.s each value flip v];
  if[t=99h;:$[98h=type key v;.z.s[0!v];raze .z.s each value v]];
  if[t=0h;:raze .z.s each v];
  if[(abs t) in 5 6 7 8 9h;:`float$(),v];
  if[(abs t)=1h;:`float$(),v];
  :`float$();
  };

valuesof:{[v]
  / a result's values, and the counts an answer may quote: its rows
  x:values1 v;
  if[(type v) in 98 99h;x,:`float$count v];
  x:x where not null x;
  :distinct x;
  };

/ ------------------------------------------------------------------ matching

/ the tolerance of number n: half a unit of its last printed digit, in its own scale
tol:{[n] :0.5*(10 xexp neg n`dp)*scale n`unit;};

/ the value number n states, in the result's own scale
stated:{[n] :(n`val)*scale n`unit;};

/ does value x match number n? A percentage may be a fraction (x*100) or already a percentage;
/ basis points a fraction (x*1e4) or already in basis points
near:{[n;x]
  / only a finite value matches: an infinity (x%0) widens its own tolerance to infinity, and a null
  / compares true, so either would match any number at all
  ok:(not null x)&(abs x)<0w;
  e:tol[n]+1e-9*abs x;
  s:stated n;
  u:n`unit;
  :ok&$[u=`pct;(e>=abs s-x)or e>=abs s-100*x;
    u=`bps;(e>=abs s-x)or e>=abs s-1e4*x;
    u in key hours;any {[e;x;s;f] (e*f)>=abs x-s*f}[e;x;s] each hours[u]%value hours;
    e>=abs s-x];
  };

/ Match whole vectors. Only generate arithmetic candidates for an unmatched number,
/ in the original operator and pair order. Format just the winning explanation.
pairs:{[n] :raze {[n;i] i,'(i+1)_til n}[n] each til n;};
derived:{[n;xs]
  xs:200 sublist xs;
  if[2>count xs;:()];
  p:pairs count xs;
  a:xs p[;0];b:xs p[;1];
  j:0;
  while[j<6;
    v:$[j=0;a+b;j=1;a-b;j=2;b-a;j=3;a*b;j=4;a%b;b%a];
    i:first where near[n;v];
    if[not null i;
      ab:p i;
      xy:xs $[j in 2 5;reverse ab;ab];
      :(first ab;v i;string[xy 0],("+";"-";"-";"*";"%";"%")[j],string xy 1)];
    j+:1];
  :();
  };

/ a fall said as a positive figure - fell 12.12% - is tried as its negative too, when it is not
/ found as written
verdicts:{[nums;rv]
  e:([]text:();pos:`long$();verdict:`symbol$();receipt:`guid$();val:`float$();how:());
  if[0=count nums;:e];
  ids:key rv;
  pv:200 sublist raze value rv;
  ow:200 sublist raze (count each value rv)#'ids;
  :{[one;n] r:one n;
    if[(`unsupported=r`verdict)and $[`fall in key n;n`fall;0b];
      x:one @[n;`val;neg];
      if[not `unsupported=x`verdict;:x]];
    :r}[verdict1[rv;ids;pv;ow]] each nums;
  };
verdict1:{[rv;ids;pv;ow;n]
    j:0;
    while[j<count ids;
      xs:rv ids j;
      i:first where near[n;xs];
      if[not null i;:`text`pos`verdict`receipt`val`how!(n`text;n`pos;`matched;ids j;xs i;"")];
      j+:1];
    j:0;
    while[j<count ids;
      d:derived[n;rv ids j];
      if[count d;:`text`pos`verdict`receipt`val`how!(n`text;n`pos;`derived;ids j;d 1;d 2)];
      j+:1];
    if[1<count ids;if[count d:derived[n;pv];
      :`text`pos`verdict`receipt`val`how!(n`text;n`pos;`derived;ow first d;d 1;d 2)]];
    / a bound - more than 100,000 - holds when a value is past it
    if[(n`bound) in `gt`lt;
      x:$[`gt=n`bound;pv where pv>=stated n;pv where pv<=stated n];
      if[count x;
        x:$[`gt=n`bound;min x;max x];
        :`text`pos`verdict`receipt`val`how!(n`text;n`pos;`derived;ow first where pv=x;x;(string x),$[`gt=n`bound;">=";"<="],string stated n)]];
    :`text`pos`verdict`receipt`val`how!(n`text;n`pos;`unsupported;0Ng;0n;"")};

summary:{[v]
  n:count v;
  c:count each group v`verdict;
  :`numbers`matched`derived`unsupported`traced!(n;0^c`matched;0^c`derived;0^c`unsupported;
    $[n;(0^c[`matched]+0^c`derived)%n;1f]);
  };

export:([numbers;valuesof;verdicts;summary]);
