/ run di.agenticq's k4unit tests, and exit 1 if any fail - for CI
/   q di/agenticq/bin/test.q -q
/ di.k4unit comes from QPATH (kdbx-modules), di.qsp as serve.q finds it (bin/path.q). The tests
/ start qsp servers of their own on qsp's equities example, and an agenticq server, on ports from
/ 20000, and remove what they write
system"l ",{[f] $[count i:where f="/";(1+last i)#f;"./"]} [string .z.f],"path.q";
if[0=count .agq.qroots;-2"cannot find di.qsp - set QSPROOT";exit 1];
k4unit:use`di.k4unit;
k4unit.verbose 1;
k4unit.moduletest`di.agenticq;
r:k4unit.getresults[];
-1"\npassed: ",string[sum r`ok],"  failed: ",string sum not r`ok;
if[0=count r;-2"no tests ran";exit 1];
{-1"FAILED: ",.Q.s1 x`code} each select from r where not ok;
exit `long$not all r`ok;
