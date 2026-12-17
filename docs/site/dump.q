/ q docs/site/dump.q -q OUT.json - what only q can say about the code, for docs/site/build.py:
/ agenticq's tool definitions (as MCP and the agent are given them) and qsp's refusal codes.
/ Run from the repository root; QSPROOT names the repository holding di/qsp (else ../qsp-mod)
r:system["cd"],"/";
q:$[count getenv`QSPROOT;getenv`QSPROOT;first system"realpath '",r,"../qsp-mod'"],"/";
.Q.m.SP:(r;q),.Q.m.SP;
qsp:use`di.qsp;
ipc:use`di.agenticq.ipc;
apim:use`di.qsp.api;
out:`tools`codes`rules!(ipc.tools[];qsp.codes[];apim.rules[qsp.policy[];`q]);
-1 .j.j out;
exit 0
