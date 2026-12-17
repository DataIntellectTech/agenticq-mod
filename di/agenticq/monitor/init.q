/ User-owned monitors. No connection owns a monitor; disconnect removes only a listener.
api:use`di.qsp.api;
jobs:(`guid$())!();
listeners:(`int$())!`symbol$();
pulseAt:0Np;
file:`;
/ Only subscriptions and alert history survive a restart. Never store the returned table.
checkpoint:{[]
  if[null file;:()];
  file set (jobs;history);
  };
restore:{[dir]
  .z.m.file:` sv (hsym dir),`monitors;
  .z.m.jobs:(`guid$())!();
  .z.m.history:(`symbol$())!();
  if[not ()~key file;
    saved:get file;
    .z.m.jobs:first saved;
    .z.m.history:last saved;
    {[id] .z.m.jobs[id;`busy]:0b;.z.m.jobs[id;`due]:.z.p;.z.m.jobs[id;`at]:0Np;.z.m.jobs[id;`ran]:0Np;
      .z.m.jobs[id;`generation]:first 1?0Ng} each key jobs];
  };
history:(`symbol$())!();
mine:{[u] :key[jobs] where u={x`owner} each value jobs;};
summary:{[j] :`id`settings`paused`at`error`lastAlert#j;};
listing:{[u] :`monitors`events!(summary each jobs mine u;$[u in key history;history u;()]);};
subscribe:{[u;w] .z.m.listeners[w]:u; :listing u;};
drop:{[w] .z.m.listeners:(enlist w) _ listeners;};
send:{[u;d]
  ws:key[listeners] where u=value listeners;
  if[count ws;
    msg:api.encode[`json;d];
    {[msg;w] @[neg w;msg;{::}]}[msg] each ws];
  };
publish:{[u] checkpoint[];send[u;listing u];};
pulse:{[] .z.m.pulseAt:.z.p;};
seconds:{[n] :("n"$1000000000*"j"$n);};
command:{[u;a]
  op:a`action;
  ids:mine u;
  if[op~"list";:listing u];
  id:$[op~"start";0Ng;"G"$a`id];
  if[op~"start";
    if[12<=count ids;'"12 monitors already running"];
    if[not 10h=type a`query;'"expected a query"];
    id:first 1?0Ng;
    while[id in key jobs;id:first 1?0Ng];
    .z.m.jobs[id]:`id`owner`query`settings`paused`busy`due`at`ran`error`lastAlert`baseline`previous`leader`outlier`generation!(
      id;u;a`query;(`action`query`id) _ a;0b;0b;.z.p;0Np;0Np;"";0Np;()!`float$();()!`float$();"";0b;first 1?0Ng);
    publish u;
    :summary jobs id];
  targets:$[a[`id]~"all";ids;enlist id];
  if[not all targets in ids;'"unknown monitor"];
  if[op~"cancel";.z.m.jobs:targets _ jobs;publish u;:listing u];
  if[not any op~/:("pause";"resume";"modify";"acknowledge");'"unknown action"];
  if[(op~"modify")and 1<>count targets;'"modify one monitor at a time"];
  do[count targets;
    i:first targets;targets:1_targets;
    j:jobs i;
    if[op~"acknowledge";j[`lastAlert]:.z.p];
    if[op~"pause";j[`paused]:1b];
    if[op~"resume";j[`paused]:0b];
    if[op~"modify";
      if[`column in key a;j[`settings]:(`above`below`move_pct`and_above`and_below`z_score) _ j`settings];
      j[`settings]:j[`settings],(`action`query`id) _ a;
      j[`baseline]:()!`float$();j[`previous]:()!`float$();j[`outlier]:0b;j[`leader]:"";j[`lastAlert]:0Np];
    if[not op~"acknowledge";j[`generation]:first 1?0Ng;j[`busy]:0b;j[`due]:.z.p];
    .z.m.jobs[i]:j];
  publish u;
  :listing u;
  };

/ at is when the last run finished, ran when it was issued: a feed's pulse while a run is under way
/ may not be in what it read, so a pulse after ran - not after at - runs it again

/ Use column names already in the result. No model-supplied expression is evaluated here.
column:{[t;name]
  c:cols t;
  i:(string c)?enlist name;
  if[(first i)>=count c;'"no column ",name," in the result - it has ",", " sv string c];
  :t c first i;
  };
measure:{[t;name]
  x:column[t;name];
  if[not type[x] in 4 5 6 7 8 9h;'name," is not a number column"];
  :"f"$x;
  };
/ each row's name as the browser has it - the JSON the result is sent as, each value as JavaScript's
/ String() writes it - so a watch on one row ("2026-10-09", "dark pool") finds it, and a column of
/ strings keeps its strings whole (string each would split them into characters)
rowname:{[x]
  :$[10h=type x;x;
    -1h=type x;$[x;"true";"false"];
    -9h=type x;$[null x;"null";(x=floor x)and 1e15>abs x;string "j"$x;string x];
    (::)~x;"null";
    string x];
  };
rownames:{[x] :rowname each .j.k api.encode[`json;x];};
evaluate:{[j;t]
  a:j`settings;
  if[not count t;:(j;())];
  y:measure[t;a`column];
  names:$[count a`axis;rownames column[t;a`axis];string til count t];
  ix:til count t;
  if[a`latest;ix:enlist last iasc column[t;a`axis];names[ix]:enlist "latest"];
  if[count a`row;ix:where names~\:a`row];
  ix:ix where not null y ix;
  if[count a`second;
    z:measure[t;a`second];
    ix:ix where not null z ix;
    if[`and_above in key a;ix:ix where z[ix]>a`and_above];
    if[`and_below in key a;ix:ix where z[ix]<a`and_below]];
  now:(names ix)!y ix;
  was:j`previous;
  base:j`baseline;
  lines:();
  if[(count now)and a`leader;
    top:first key[now] where value[now]=max value now;
    if[(count j`leader)and not top~j`leader;lines,:enlist top," now leads"];
    j[`leader]:top];
  if[(`z_score in key a)and count ix;
    vals:y iasc column[t;a`axis];
    sample:-1_ vals where not null vals;
    hit:(3<=count sample)and(dev sample)>0;
    if[hit;hit:abs[last[vals]-avg sample]>a[`z_score]*dev sample];
    if[hit and not j`outlier;lines,:enlist "outlier ",string last vals];
    j[`outlier]:hit];
  do[count ix;
    k:first ix;ix:1_ix;
    n:names k;v:y k;
    before:$[any n~/:key was;first was enlist n;0n];
    hit:0b;
    suffix:"";
    if[`above in key a;hit:hit or (v>a`above)and not before>a`above];
    if[`below in key a;hit:hit or (v<a`below)and ((null before)or before>=a`below)];
    if[`move_pct in key a;
      if[not any n~/:key base;base[enlist n]:enlist v];
      b:first base enlist n;
      if[(0<>b)and (100*abs[(v-b)%b])>=a`move_pct;hit:1b;suffix:" from ",string b;base[enlist n]:enlist v]];
    if[hit;lines,:enlist n," ",a[`column]," ",string[v],suffix]];
  j[`baseline]:(key[base] inter key now)#base;
  j[`previous]:now;
  :(j;lines);
  };
failed:{[id;reason]
  j:jobs id;
  j[`busy]:0b;j[`paused]:1b;j[`error]:reason;
  .z.m.jobs[id]:j;
  publish j`owner;
  };
finish:{[id;result]
  j:jobs id;
  j[`busy]:0b;j[`at]:.z.p;j[`error]:"";
  u:j`owner;
  / evaluated on every row; the page is sent the rows it can show - the latest, for a time series
  e:evaluate[j;result`full];
  j:first e;
  lines:last e;
  event:()!();
  if[count lines;
    if[(null j`lastAlert)or .z.p>=j[`lastAlert]+seconds j[`settings;`cooldown];
      j[`lastAlert]:.z.p;
      event:`id`name`at`message`receipt!(id;j[`settings;`name];.z.p;"; " sv 10 sublist lines;result[`receipt;`id]);
      old:$[u in key history;history u;()];
      .z.m.history[u]:100 sublist (enlist event),old]];
  .z.m.jobs[id]:j;
  if[count event;checkpoint[]];
  ax:j[`settings;`axis];
  late:j[`settings;`latest] or $[count ax;@[{abs[type column[x;y]] within 12 19h}[result`full];ax;0b];0b];
  shown:$[late;result`tail;result`head],enlist[`receipt]!enlist result`receipt;
  send[u;`monitor`data`event!(summary j;shown;event)];
  };
done:{[id;gen;r]
  if[not id in key jobs;:()];
  if[not gen~jobs[id;`generation];:()];
  if[not first r;:failed[id;last r]];
  @[finish[id];last r;failed[id]];
  };
tick:{[run]
  ids:key jobs;
  do[count ids;
    id:first ids;ids:1_ids;
    j:jobs id;
    if[not j[`paused] or j[`busy] or j[`due]>.z.p;
      if[(null j`at)or(not j[`settings;`stream])or(pulseAt>j`ran)or .z.p>=j[`at]+0D00:01;
        .z.m.jobs[id;`busy]:1b;
        .z.m.jobs[id;`ran]:.z.p;
        .z.m.jobs[id;`due]:.z.p+seconds j[`settings;`every];
        .[run;(j`owner;j`query;done[id;j`generation]);{[i;e] failed[i;e]}[id]]]]];
  };
export:([restore;command;subscribe;drop;pulse;tick]);
