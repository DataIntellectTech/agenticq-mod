/ the module search path for agenticq's scripts (serve.q, test.q): this repository, then di.qsp's.
/ agenticq uses di.qsp as a library (its parse trees, its refusal codes, its renderer), and needs
/ the 0.4.0 contract, so di.qsp is found here and put first - left to QPATH, an older copy elsewhere
/ could load in its place. QSPROOT names the repository holding di/qsp; else it is beside
/ di.agenticq (as in kdbx-modules), else the qsp-mod repository beside this one, else QPATH's.
/ Leaves .agq.root, this repository, absolute
.agq.root:{[f] d:$[count i:where f="/";(1+last i)#f;"./"]; d:$["/"=first d;d;system["cd"],"/",d]; :(first system"realpath '",d,"../../..'"),"/";} string .z.f;
if[not @[{get x;1b};`.Q.m.SP;0b];-2"agenticq needs KDB-X";exit 1];
.agq.qroots:{x where {$[count x;not ()~key hsym`$x,"/di/qsp/init.q";0b]} each x} (getenv`QSPROOT;.agq.root;@[{first system"realpath '",x,"' 2>/dev/null"};.agq.root,"../qsp-mod";""]);
.Q.m.SP:(enlist .agq.root),({$["/"=last x;x;x,"/"]} each (1&count .agq.qroots)#.agq.qroots),.Q.m.SP;
