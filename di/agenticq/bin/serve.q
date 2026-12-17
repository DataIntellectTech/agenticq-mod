/ start agenticq: its calls over kdb IPC, for the edge service, q clients and admins, answered from
/ the qsp server it points at - whatever holds the data behind that
/   q di/agenticq/bin/serve.q -port 8090 -qsp localhost:5100 -login agenticq -U users.txt -edge edge
/ then the edge, for the browser chat, MCP and the models (docs/edge.md). Or both at once, from one
/ config file: agenticq up (README.md)
/ options
/   -port N          the IPC port (default 8090)
/   -qsp HOST:PORT   the qsp server (default localhost:5100). Serve one with qsp-mod's
/                    di/qsp/bin/serve.q: the data in its process, behind a gateway it evaluates at,
/                    or across an estate its compiler plans for
/   -login L         the gateway login agenticq gives qsp - one of the policy's gateways (default
/                    agenticq); -pass P its password (default env:QSP_PASS)
/   -U FILE          q's logins, user:password lines, as written (no comments). Every login needs one:
/                    the policy's users, the edge's, admins'
/   -edge L          IPC logins of the edge service: they name the user, answered by deferred response
/   -admins A B      IPC logins that may ask for suggestions, alerts and metrics
/   -store DIR       where sessions are kept (default $TMPDIR/agenticq-store). They hold chats and
/                    the query results in them: give a protected directory
/   -retention DAYS  rows of the store older than this dropped when it opens (default: kept forever)
/   -workspace DIR   users' workspaces (default: none)
/   -autofix         let the browser chat and MCP clients have fixes applied for them
/   -public          answer other machines (an edge on another host), not only this one
/ A password is named, never given: "env:VAR" reads it from the environment

system"l ",{[f] $[count i:where f="/";(1+last i)#f;"./"]} [string .z.f],"path.q";
if[0=count .agq.qroots;-2"agenticq: cannot find di.qsp - set QSPROOT to the repository that holds di/qsp";exit 1];
o:.Q.opt .z.x;
opt:{[k;d] :$[k in key o;" " sv o k;d];};
die:{[m] -2"agenticq: ",m; exit 2};
tmp:$[count t:getenv`TMPDIR;t;"/tmp"];
secret:{[pw] :$[pw like "env:*";getenv`$4_pw;pw];};

if[count bad:(key o) inter `example`large`db`policy`exec;
  die"-",(string first bad)," is gone: agenticq points at a qsp server. Serve the data with qsp-mod's di/qsp/bin/serve.q, and give -qsp HOST:PORT"];
if[not any .z.X in ("-u";"-U");die"nothing would check a login's password - start q with -U FILE (user:password lines)"];

/ floats as text - the results sent to the edge and the model as JSON, and saved as csv or json - at
/ 15 significant digits: q's default of 7 sends 38502812.37 as 3.850281e+07, so the model quotes a
/ figure no receipt holds. 15 is every digit a decimal has without binary noise (0.1, not
/ 0.10000000000000001)
system"P 15";

qsp:use`di.qsp;
agq:use`di.agenticq;

hp:":" vs opt[`qsp;"localhost:5100"];
if[(2<>count hp)or null "J"$hp 1;die"-qsp takes HOST:PORT"];
bk:([host:hp 0;port:"J"$hp 1;login:`$opt[`login;"agenticq"];pass:secret opt[`pass;"env:QSP_PASS"]]);

cfg:([port:"J"$opt[`port;"8090"];public:`public in key o]);
if[`workspace in key o;cfg[`workspaceroot]:hsym`$opt[`workspace;""]];
if[`autofix in key o;cfg[`autofixclients]:`browser`mcp];
if[count pu:getenv`AGENTICQ_PULSE_USER;cfg[`pulseuser]:`$pu];
if[`admins in key o;cfg[`admins]:`$o`admins];
if[`edge in key o;cfg[`edges]:`$o`edge];
/ an edge login q's -U does not know is refused before agenticq sees it, as an "Authentication error"
/ the edge cannot explain: say so here
if[`edge in key o;
  uf:$[count i:where .z.X~\:"-U";.z.X 1+first i;""];
  if[0=count uf;die"-edge needs -U FILE, with a line LOGIN:PASSWORD for each edge login"];
  un:`${(x?":")#x} each read0 hsym`$uf;
  if[count m:(`$o`edge) except un;
    die"the edge login ",(", " sv string m)," is not in ",uf,": add a line ",string[first m],":PASSWORD to it, and start the edge with that password in EDGE_PASS"]];
/ -retention DAYS: what the store keeps - sessions, messages (which hold query results), turns,
/ queries, files, checks, usage and alerts - older rows dropped when it opens. Left out, forever
if[`retention in key o;
  rd:"J"$opt[`retention;""];
  if[(null rd)or rd<1;die"-retention takes a whole number of days"];
  cfg[`retention]:(`sessions`messages`turns`queries`files`checks`usage`alerts)!8#rd*1D];
if[not `store in key o;-2"agenticq: the store - chats, and the query results in them - is under ",tmp,": give -store DIR to keep it anywhere else"];

@[agq.init;`backend`store`config!(bk;opt[`store;tmp,"/agenticq-store"];cfg);die];
port:@[agq.serve;::;die];

-1"";
-1"  agenticq ",agq.version,"   IPC on port ",string port;
-1"  qsp          ",opt[`qsp;"localhost:5100"]," ",((agq.health[])`qsp)," (as ",string[bk`login],"; library ",qsp.version," from ",.Q.m.mp[`di.qsp],")";
-1"  access       ",$[`public in key o;"public";"this machine only"];
-1"  workspaces   ",$[`workspace in key o;opt[`workspace;""];"off"];
-1"  edge         ",$[`edge in key o;"logins ",(", " sv o`edge),": start the edge against port ",string[port];"none - give -edge LOGIN for the browser chat and MCP"];
-1"";
