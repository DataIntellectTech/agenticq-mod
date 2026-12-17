/ mkhdb.q - Marchland Power Networks: a GB electricity distribution network operator's HDB
/   q examples/gridops/data/mkhdb.q DIR [-scale small|full]
/ .
/ A fictional DNO with five depots, from 33/11kV primary substations down to the customers on each
/ LV way, over the autumn of 2026 - and Storm Corin, which crosses the west of the region on Saturday
/ 2026.11.14. Everything is synthetic: names, addresses, MPANs (prefix 99, which no GB distributor
/ uses), phone numbers (Ofcom's 07700 900xxx drama range) and postcodes (areas XA to XE, which do not
/ exist). The rules the policy enforces are real ones: the Priority Services Register, smart meter
/ data privacy, Ofgem's interruption measures, the statutory voltage range.
/ .
/ -scale small   3 depots, 2 primaries each, 3 feeders a primary, 7 days around the storm (~6k customers)
/ -scale full    5 depots, 4 primaries each, 6 feeders a primary, 91 days, 2026.09.01 to 2026.11.30
/                (~65k customers, ~180M smart meter readings, ~16M SCADA minutes): a few minutes to build
/ .
/ The stories in the data, and what finds them, are in examples/gridops/README.md.



/ ------------------------------------------------------------------ helpers
pi:acos -1f;
nrm:{[n] sqrt[-2*log 1-n?1f]*cos 2*pi*n?1f};           / n standard normal draws
pick:{[n;x] x n?count x};                               / n draws from a list
r2:{0.01*floor 0.5+100*x};                              / round to 2 places
r1:{0.1*floor 0.5+10*x};
r3:{0.001*floor 0.5+1000*x};
pad:{[n;x] (neg n)#(n#"0"),string x};                   / zero-padded number as a string
say:{-1 string[.z.T]," ",x};

/ ------------------------------------------------------------------ configuration
/ one row per depot; small takes the first three, with fewer primaries and feeders
DEPOTS:([] depot:`ASHMERE`BRACKENFORD`CALDERWICK`DENHOLT`EASTWOLD;
  code:`ASH`BRK`CAL`DEN`EAS;
  town:("Ashmere";"Brackenford";"Calderwick";"Denholt";"Eastwold");
  area:("XA";"XB";"XC";"XD";"XE");
  character:`coastal`rural`urban`urban`mixed;
  overhead:0.80 0.72 0.12 0.18 0.48;                    / share of HV circuit length on poles
  lat:52.42 52.18 52.05 51.93 52.30;
  lon:-3.32 -3.05 -2.71 -2.48 -2.22;
  exposure:1.00 0.85 0.45 0.35 0.55);                   / how much of Storm Corin's gust reaches it

SCALES:`small`full!(
  `depots`primaries`feeders`days!(3;2;3;2026.11.11+til 7);
  `depots`primaries`feeders`days!(5;4;6;2026.09.01+til 91));

PRIMARYNAMES:`ASH`BRK`CAL`DEN`EAS!(
  ("Quay";"Harbour Road";"Penlan";"Saltings");
  ("Forge";"Wychwood";"Ridgeway";"Hollins");
  ("Meadows";"Northgate";"Canal Basin";"St Anne's");
  ("Ironworks";"Station";"Parkside";"Furnace Lane");
  ("Solar Park";"Fenside";"Wold Top";"Marshfield"));

STREETS:("Kiln";"Mill";"Church";"Station";"Orchard";"Chapel";"Meadow";"Quarry";"Forge";"Well";
  "Brook";"Castle";"Victoria";"Albert";"Rectory";"Bridge";"Willow";"Ash";"Rowan";"Hawthorn";"Oak";
  "Beech";"Larch";"Heron";"Kestrel";"Lark";"Fern";"Bramble";"Harbour";"Tannery";"Weaver";"Cooper");
SUFFIXES:("Lane";"Road";"Close";"Way";"Street";"Avenue";"Drive";"Terrace";"Gardens";"Court");
FIRST:("Alys";"Bethan";"Carys";"Dafydd";"Eleri";"Ffion";"Gareth";"Huw";"Iwan";"Jac";"Kate";"Lowri";
  "Megan";"Nia";"Owain";"Rhys";"Sian";"Tomos";"Wyn";"Amir";"Priya";"Daniel";"Grace";"Harry";"Isla";
  "James";"Leah";"Mohammed";"Oliver";"Rosa";"Sam";"Zara";"Edward";"Margaret";"Joan";"Brian";"Pauline";
  "Keith";"Doreen";"Graham");
LAST:("Jones";"Davies";"Evans";"Williams";"Thomas";"Roberts";"Hughes";"Lewis";"Morgan";"Griffiths";
  "Price";"Powell";"Pritchard";"Bevan";"Lloyd";"Owen";"Probert";"Watkins";"Vaughan";"Rees";"Khan";
  "Patel";"Smith";"Taylor";"Brown";"Wilson";"Walker";"Harris";"Clarke";"Turner");

/ the Priority Services Register's needs, as this DNO records them; medically dependent: the
/ customer relies on electrically powered medical equipment
NEEDS:([] need:`pensionable_age`disability`chronic_illness`under5`partially_sighted`hearing_impaired,
    `dementia`mental_health`restricted_movement`temporary_post_hospital,
    `heart_lung_ventilator`oxygen_concentrator`kidney_dialysis`nebuliser`stairlift_hoist`careline_telecare`medicine_refrigeration;
  weight:30 12 10 7 3 3 4 4 4 2 1.2 2 0.8 1.4 2.5 6 3f;
  medDep:(10#0b),(4#1b),3#0b);                          / ventilator, oxygen, dialysis, nebuliser

/ ------------------------------------------------------------------ the network (reference tables)
/ named feeders and secondaries the stories need, whatever the scale
STORY:`overload`overloadfeeders`treefeeder`pvfeeder`pvsub!(`CAL_P1;`$"CAL_P1_F0",/:string 1+til 3;`$"BRK_P2_F03";`$"EAS_P1_F02";`$"EAS_P1_F02_S004");

network:{[sc]
  dep:sc[`depots]#DEPOTS;
  P:sc`primaries; F:sc`feeders;
  / primaries: 33/11kV substations, two transformers each; firm capacity is what survives losing one
  prim:raze {[P;d]
    urb:d[`character] in `urban;
    ([] primary:`$string[d`code],/:"_P",/:string 1+til P; depot:P#d`depot;
      name:`$(d[`town]," "),/:(PRIMARYNAMES d`code) til P;
      firmMva:$[urb;20 24 24 30;12 10 15 12] til P;
      transformers:P#2; lat:d[`lat]+r3 0.04*nrm P; lon:d[`lon]+r3 0.06*nrm P)}[P] each dep;
  / Calder Meadows primary: a new estate on a 20 MVA site that was firm for the town it was built for
  prim:update firmMva:20 from prim where primary=STORY`overload;
  / HV (11kV) feeders out of each primary
  hv:raze {[F;dep;p]
    d:first select from dep where depot=p`depot;
    rur:d[`character] in `coastal`rural;
    oh:0f|1f&d[`overhead]+0.12*nrm F;
    ([] hvFeeder:`$string[p`primary],/:"_F",/:pad[2] each 1+til F; primary:F#p`primary; depot:F#p`depot;
      lengthKm:r1 $[rur;18+F?26f;3+F?6f]; overheadPct:r1 100*oh;
      ratingA:$[rur;F?300 350 400;F?400 450 500];
      circuit:?[oh>0.6;`overhead;?[oh<0.25;`underground;`mixed]])}[F;dep] each prim;
  / normally open points: each feeder can be back-fed from the next one on its primary
  hv:update nop:{(1_x),1#x} hvFeeder by primary from hv;
  / secondaries (11kV/LV distribution substations), in order along each feeder from the primary
  sec:raze {[dep;f]
    d:first select from dep where depot=f`depot;
    ch:d`character; n:$[ch in `coastal`rural;14+first 11?11;ch=`urban;7+first 6?6;10+first 7?7];
    pole:(n?1f)<$[ch in `coastal`rural;0.92;ch=`urban;0.05;0.5];
    kva:?[pole;n?25 50 50 100 100 200;n?315 500 500 800 1000];
    pn:"I"$string[f`primary] 5; fn:"I"$-2#string f`hvFeeder;
    ([] secondary:`$string[f`hvFeeder],/:"_S",/:pad[3] each 1+til n; hvFeeder:n#f`hvFeeder; primary:n#f`primary; depot:n#f`depot;
      pos:1+til n; mounting:?[pole;`pole;`ground]; ratingKva:kva;
      sector:`$(d[`area],string[pn]," "),/:string 1+(fn+til n) mod 9;
      lat:d[`lat]+r3 0.08*nrm n; lon:d[`lon]+r3 0.12*nrm n)}[dep] each hv;
  `prim`hv`sec`dep!(prim;hv;sec;dep)};

/ customers on each secondary: one row per MPAN (a metering point)
customers:{[N]
  sec:N`sec; dep:N`dep;
  ncust:{[m;k] $[m=`pole;2+floor k%4+3?1f;40+floor (k%10)*0.6+3?0.4]}'[sec`mounting;sec`ratingKva];
  ncust:{x 0}each ncust;
  c:([] secondary:raze ncust#'sec`secondary);
  c:c lj `secondary xkey select secondary,hvFeeder,primary,depot,sector,mounting from sec;
  n:count c;
  town:(exec depot!town from dep) c`depot;
  meadows:c[`hvFeeder] in STORY`overloadfeeders;               / Calder Meadows: a new all-electric estate
  pvrise:c[`secondary]=STORY`pvsub;                            / Fenside Rise: solar on most roofs
  industrial:c[`primary]=`DEN_P1;
  nondom:(n?1f)<?[industrial;0.22;?[c[`depot] in `CALDERWICK`DENHOLT;0.10;0.07]];
  ev:(not nondom)&(n?1f)<?[meadows;0.48;?[c[`depot]=`CALDERWICK;0.11;0.07]];
  hp:(not nondom)&(n?1f)<?[meadows;0.60;?[c[`depot] in `ASHMERE`BRACKENFORD;0.06;0.04]];
  pv:(n?1f)<?[pvrise;0.78;?[c[`depot]=`EASTWOLD;0.16;0.06]];
  kwp:?[pv;?[pvrise;4+n?2.5;2.5+n?2f];0f];
  smart:(n?1f)<?[meadows|pvrise;0.92;0.62];
  street:STREETS (floor (count STREETS)*n?1f);
  mp:`$"99",/:pad[11] each 10000123+til n;
  addr:{x," ",y," ",z}'[string 1+n?160;street,'" ",/:SUFFIXES n?count SUFFIXES;town];
  pc:`$string[c`sector],'(n?"ABDEFGHJLNPQRSTUWXYZ"),'(n?"ABDEFGHJLNPQRSTUWXYZ");
  c:update mpan:mp, customerType:?[nondom;`nondomestic;`domestic], address:addr, postcode:pc,
    smartMeter:smart, ev:ev, heatPump:hp, pv:pv, pvKwp:r1 kwp,
    estate:?[meadows;`$"Calder Meadows";?[pvrise;`$"Fenside Rise";`]],
    kwScale:r3 exp 0.35*nrm n,
    lvWay:?[c[`mounting]=`pole;1;1+n?4]
    from c;
  `mpan`customerType xcols c};

/ the Priority Services Register: who is vulnerable in an outage, and how to reach them
psr:{[c]
  d:select from c where customerType=`domestic;
  d:select from d where (count[d]?1f)<0.19;
  n:count d;
  w:NEEDS`weight;
  need:NEEDS[`need] (sums w) binr n?sum w;
  md:(exec need!medDep from NEEDS) need;
  r:([] mpan:d`mpan; depot:d`depot; need:need; medDep:md;
    extraNeeds:n?0 0 0 1 1 2;
    name:`$(pick[n;FIRST]),'" ",/:pick[n;LAST];
    phone:`$"07700 9",/:pad[5] each n?100000;
    contactPref:pick[n;`phone`phone`phone`text`carer`doorstep];
    carerPhone:?[(n?1f)<0.35;`$"07700 9",/:pad[5] each n?100000;`];
    doorstepPassword:pick[n;`bluebell`kingfisher`saltmarsh`lantern`hazelnut`winter`harbour`orchard`swallow`granite];
    registered:2014.01.01+n?4400);
  / suppliers and DNOs must check PSR details at least every two years; some never were
  r:update lastVerified:registered|2026.11.01-n?900 from r;
  r:update lastVerified:registered from r where (n?1f)<0.10;
  r};

/ the story's customer: oxygen at home, on the tree feeder's faulted section, with a phone number
/ that stopped working years ago and no carer on file
storycustomer:{[C;P;R]
  inc:first select from R[`inc] where hvFeeder=STORY`treefeeder, kind=`permanent, STORMDAY=`date$startTime;
  m:first exec mpan from C where secondary=inc`faultSecondary, customerType=`domestic;
  P:delete from P where mpan=m;
  P,:`mpan`depot`need`medDep`extraNeeds`name`phone`contactPref`carerPhone`doorstepPassword`registered`lastVerified!(m;`BRACKENFORD;`oxygen_concentrator;1b;1;`$"Doreen Prothero";`$"07700 900417";`phone;`;`kingfisher;2016.03.14;2016.03.14);
  `mpan xasc P};

/ the people who go out to the network, the DNO's own and its contractors'
crews:{[dep]
  raze {[d]
    c:string d`code;
    own:([] crew:`$c,/:("_OHL1";"_OHL2";"_OHL3";"_CBL1";"_FR1";"_FR2"); depot:6#d`depot;
      company:6#`MPN; kind:`overhead`overhead`overhead`cable`faultRestoration`faultRestoration;
      lead:`$(6?FIRST),'" ",/:6?LAST; size:2 2 3 3 2 2);
    vegco:$[d[`depot] in `ASHMERE`BRACKENFORD`EASTWOLD;`Greenline;`ArborWest];
    con:([] crew:`$c,/:("_VEG1";"_VEG2";"_CIV1"); depot:3#d`depot;
      company:(vegco;vegco;`PylonCivils); kind:`vegetation`vegetation`civils;
      lead:`$(3?FIRST),'" ",/:3?LAST; size:3 3 4);
    own,con} each 0!dep};

/ ------------------------------------------------------------------ weather, every 10 minutes per depot
/ the season cools from 15C to 5C; a cold snap from 24 to 27 November; Storm Corin crosses from the
/ coast (Ashmere) eastward on 2026.11.14, gusting to 80 mph; a thunderstorm over the east on 2026.09.19;
/ a lesser gale on 2026.10.09
STORMDAY:2026.11.14;
weather:{[dep;days]
  nd:count days; slots:144;
  raze {[days;nd;slots;d]
    i:til nd*slots; dd:days i div slots; s:i mod slots; h:s%6f;             / hour of day, fractional
    doy:dd-2026.09.01;
    / daily mean temperature: a random walk around the seasonal line, a cold snap late November
    walk:ema[0.35;3*nrm nd];
    tmean:(15f-0.105*til nd)+walk+?[days within 2026.11.24 2026.11.27;-6f;0f];
    t:tmean[i div slots]+3.2*sin 2*pi*(h-9)%24;
    t:t-?[d[`character]=`coastal;0f;0.6];
    / wind: a daily mean, gusting 1.4 to 1.7 times it
    wmean:(?[days=STORMDAY;12f;8+nd?9f])[i div slots]*1+0.25*sin 2*pi*(h-15)%24;
    / Storm Corin: a bell over the day, peaking an hour later for each depot further east
    pk:9+2.2*(DEPOTS[`depot]?d`depot);
    corin:(dd=STORMDAY)*d[`exposure]*exp neg ((h-pk) xexp 2)%2*3.4 xexp 2;
    corin+:(dd=STORMDAY-1)*d[`exposure]*0.35*exp neg ((h-24-pk) xexp 2)%2*3.4 xexp 2;
    corin+:(dd=STORMDAY+1)*d[`exposure]*0.35*exp neg ((h+24-pk) xexp 2)%2*3.4 xexp 2;
    gale:(dd=2026.10.09)*0.55*d[`exposure]*exp neg ((h-16) xexp 2)%2*4 xexp 2;
    wind:wmean+(46*corin)+28*gale;
    gust:(1.38*wind)+1.5*abs nrm count i;
    / cloud, rain, lightning
    cloud:0f|1f&(0.3+nd?0.7)[i div slots]+0.1*nrm count i;
    cloud:?[dd=STORMDAY;1f;cloud];
    rain:r1 0f|?[cloud>0.75;(cloud-0.75)*8*abs nrm count i;0f]+6*corin;
    thunder:(dd=2026.09.19)&(h within 13.5 18.5)&d[`depot] in `EASTWOLD`DENHOLT;
    strikes:?[thunder;(count i)?6;0];
    ([] date:dd; time:dd+0D00:10*s; depot:count[i]#d`depot; tempC:r1 t; windMph:r1 wind; gustMph:r1 gust;
      rainMm:rain; cloud:r2 cloud; lightning:strikes)}[days;nd;slots] each 0!dep};

/ ------------------------------------------------------------------ faults, and how the network was restored
/ Each feeder's chance of a fault, hour by hour, rises with the gust on its overhead line (and with
/ lightning); underground cable fails at a low steady rate. A permanent HV fault locks the feeder's
/ breaker out; control restores the section upstream of the fault by remote switching, crews back-feed
/ the section beyond it from the next feeder (manual switching), and the faulted section waits for the
/ repair. Nobody climbs a pole while it gusts over 50 mph, so in the storm the crews wait for the wind.
SAFEGUST:50f;
TREEDATES:2026.09.24 2026.10.02 2026.10.09 2026.10.15 2026.10.22 2026.10.28 2026.11.03 2026.11.07 2026.11.10 2026.11.12 2026.11.13;

/ the first ten-minute slot at or after t when a depot's gust is below SAFEGUST
calmat:{[CALM;d;t] c:CALM d; c (c binr t)};

causeof:{[n;oh;gust;strikes]
  r:n?1f; ug:(n?1f)>oh;
  ?[strikes>0;`lightning;?[gust>45;?[r<0.7;`weather_wind;`tree];
    ?[ug;?[r<0.6;`cable_fault;?[r<0.85;`third_party;`unknown]];
      ?[r<0.25;`tree;?[r<0.55;`equipment_failure;?[r<0.67;`animal;?[r<0.75;`third_party;`unknown]]]]]]]};

faults:{[N;W]
  hv:N`hv;
  H:0!select gust:max gustMph, strikes:sum lightning by depot, date, hr:`int$time.hh from W;
  X:ej[`depot;select hvFeeder,depot,oh:overheadPct%100,len:lengthKm from hv;H];
  X:update wf:1+(0f|(gust-35)%5) xexp 3.2, lf:1+3*strikes from X;
  X:update hp:1e-4*((oh*wf*lf)+0.6*1-oh)*0.5|len%20, ht:4e-4*oh*wf*lf*0.5|len%20 from X;
  n:count X;
  X:update perm:(n?1f)<hp, trans:(n?1f)<ht, t:(date+`timespan$0D01*hr)+0D00:01*n?60 from X;
  / the story's feeder: its faults are the script's
  X:update perm:0b, trans:0b from X where hvFeeder=STORY`treefeeder;
  P:select t, hvFeeder, depot, gust, strikes, oh from X where perm;
  P:update cause:causeof[count P;oh;gust;strikes] from P;
  T:select t, hvFeeder, depot, gust, strikes, oh from X where trans, not perm;
  T:update cause:?[strikes>0;`lightning;?[gust>45;`weather_wind;(count T)?`tree`animal`unknown`weather_wind]] from T;
  days:exec distinct date from W;
  / scripted: the tree feeder's repeat trips, its storm lockout, and a digger through a cable in Denholt
  tt:TREEDATES where TREEDATES in days;
  T,:([] t:tt+0D06:10+0D00:01*count[tt]?720; hvFeeder:count[tt]#STORY`treefeeder; depot:`BRACKENFORD;
        gust:0n; strikes:0; oh:0n; cause:`tree);
  if[STORMDAY in days; P,:([] t:enlist STORMDAY+0D08:41; hvFeeder:STORY`treefeeder; depot:`BRACKENFORD; gust:0n; strikes:0; oh:0n; cause:`tree)];
  if[2026.10.21 in days; P,:([] t:enlist 2026.10.21D10:12; hvFeeder:`DEN_P2_F04; depot:`DENHOLT; gust:0n; strikes:0; oh:0n; cause:`third_party)];
  `P`T!(`t xasc P;`t xasc T)};

incid:{[t;i] `$"INC_",(string[`date$t] except "."),"_",pad[4] i};
mn:{0D00:01*x};

/ every permanent HV fault restored in stages; LV faults restored in one; transients counted as short
/ interruptions. Returns the incidents, their stages, and one row per customer interrupted
restore:{[N;W;F;C]
  sec:N`sec; hv:N`hv;
  CALM:exec time by depot from W where gustMph<SAFEGUST;
  DAYGUST:exec (depot,'date)!gust from select gust:max gustMph by depot,date from W;
  P:F`P; T:F`T;
  inc:(); stg:(); busy:(`symbol$())!`timestamp$(); active:([] depot:`symbol$(); until:`timestamp$());
  seq:0;
  i:0;
  while[i<count P;
    r:P i; f:r`hvFeeder; t:r`t; d:r`depot;
    if[not (busy f)>t;
      fs:exec secondary from sec where hvFeeder=f; n:count fs;
      conc:1+exec count i from active where depot=d, until>t;
      m:1+0.3*conc-1;
      story:(f=STORY`treefeeder)&STORMDAY=`date$t;
      k:$[story;2|n div 3;1+first 1?n];
      j:$[story;n&k+3;n&k+first 1?4];
      tR:t+mn 5+(first 1?15)+floor 10*m-1;
      tM:calmat[CALM;d;t+mn 30+first 1?30]; tM:(t+0D01)^tM;
      tM:tM+mn floor (40+first 1?80)*m;
      tP:calmat[CALM;d;t+0D01]; tP:(t+0D02)^tP;
      tP:(tM+0D00:20)|tP+mn floor (150+first 1?240)*m;
      if[story; tR:t+mn 17; tM:STORMDAY+0D16:47; tP:(STORMDAY+1)+0D03:32];
      seq+:1; id:incid[t;seq];
      st:();
      if[k>1; st,:enlist `incidentId`time`stage`method`secondary!(id;tR;1;`remote;fs til k-1)];
      if[j<n; st,:enlist `incidentId`time`stage`method`secondary!(id;tM;1+count st;`manual;fs j+til n-j)];
      st,:enlist `incidentId`time`stage`method`secondary!(id;tP;1+count st;`repair;fs (k-1)+til 1+j-k);
      stg,:st;
      inc,:enlist `incidentId`startTime`hvFeeder`depot`level`kind`cause`faultSecondary`way!(id;t;f;d;`HV;`permanent;r`cause;fs k-1;0);
      busy[f]:tP; active,:([] depot:enlist d; until:enlist tP)];
    i+:1];
  / LV faults: one secondary (or one LV way of it) off until a crew replaces the fuse or repairs the cable
  sd:sec cross ([] date:asc distinct W`date);
  sd:update wf:{[g;d;x] 1+(0f|((g d,'x)-35)%5) xexp 3.2}[DAYGUST;depot;date] from sd;
  sd:update p:?[mounting=`pole;0.0006*1+sqrt wf-1;0.0011] from sd;
  sd:select from sd where (count[sd]?1f)<p;
  nl:count sd;
  sd:update windy:(mounting=`pole)&wf>20, way:?[mounting=`pole;0;1+nl?4] from sd;
  sd:update t:date+?[windy;0D07+mn nl?480;mn nl?1440] from sd;
  sd:update cause:?[windy;`weather_wind;nl?`cable_fault`cable_fault`fuse_overload`equipment_failure`third_party`unknown] from sd;
  sd:`t xasc sd;
  / a feeder already off hides its LV faults: they are found when it comes back, so not drawn here
  i:0;
  while[i<nl;
    r:sd i; t:r`t; d:r`depot;
    if[not (busy r`hvFeeder)>t;
      conc:exec count i from active where depot=d, until>t;
      m:1+0.15*conc;
      tP:$[r[`mounting]=`pole;(t+0D01)^calmat[CALM;d;t+mn 45+first 1?60];t+mn 45+first 1?60];
      tP:tP+mn floor (60+first 1?150)*m;
      seq+:1; id:incid[t;seq];
      stg,:enlist `incidentId`time`stage`method`secondary!(id;tP;1;`repair;enlist r`secondary);
      inc,:enlist `incidentId`startTime`hvFeeder`depot`level`kind`cause`faultSecondary`way!(id;t;r`hvFeeder;d;`LV;`permanent;r`cause;r`secondary;r`way)];
    i+:1];
  inc:`startTime xasc inc;
  stg:ungroup stg;
  stg:stg lj `secondary xkey select secondary, hvFeeder from sec;
  / one row per customer interrupted: off when the fault happened, on when their section was restored
  ci:select incidentId, secondary, onTime:time, method from stg;
  ci:ci lj `incidentId xkey select incidentId, offTime:startTime, level, way from inc;
  ci:ej[`secondary;ci;select mpan, secondary, lvWay from C];
  ci:select from ci where (way=0) or way=lvWay;
  ci:ci lj `secondary xkey select secondary, depot from sec;
  ci:select incidentId, mpan, depot, secondary, offTime, onTime, durationMin:`int$(onTime-offTime)%0D00:01, method from ci;
  ci:select from ci where durationMin>=3;
  / incidents: Ofgem's measures - customers interrupted (3 minutes or more) and customer minutes lost
  agg:select customersInterrupted:count i, customerMinutesLost:`long$sum durationMin, endTime:max onTime by incidentId from ci;
  inc:inc lj agg;
  inc:update primary:(exec hvFeeder!primary from hv) hvFeeder from inc;
  / transients: the breaker tripped and reclosed - a short interruption for everyone on the feeder
  fc:exec count i by hvFeeder from C;
  tr:([] startTime:T`t; hvFeeder:T`hvFeeder; depot:T`depot; level:`HV; kind:`transient; cause:T`cause; faultSecondary:`; way:0);
  tr:update incidentId:incid'[startTime;seq+1+til count tr], primary:(exec hvFeeder!primary from hv) hvFeeder,
    customersInterrupted:0, customerMinutesLost:0, endTime:startTime+0D00:00:22, shortInterruptions:fc hvFeeder from tr;
  inc:update shortInterruptions:0 from inc;
  inc:delete way from `startTime xasc inc,(cols inc)#tr;
  / numbered by day, in the order they happened
  dd:`date$inc`startTime;
  new:incid'[inc`startTime;raze {1+til count x} each (where differ dd) cut dd];
  ren:(inc`incidentId)!new;
  inc:update incidentId:new from inc;
  stg:update incidentId:ren incidentId from select incidentId, time, stage, method, secondary from stg;
  stg:stg lj `secondary xkey select secondary, depot from sec;
  ci:update incidentId:ren incidentId from ci;
  `inc`stg`ci!(inc;stg;ci)};

/ ------------------------------------------------------------------ after the fault: ETRs, welfare, calls, generators, work orders, events
ENDT:{[days] 1+last days};                            / the end of the data, midnight after its last day
stormy:{[t] (`date$t) within STORMDAY+0 1};
expn:{[n;m] neg m*log 1-n?1f};                         / exponential draws, mean m
wo:{[t;i] `$"WO_",(4#2_string[`date$t] except "."),"_",pad[5] i};

/ estimated times of restoration as given to customers: optimistic in a storm, revised as crews report
etrs:{[R]
  stg:select restore:max time, first2:min time by incidentId from R`stg;
  inc:select from (R[`inc] lj stg) where kind=`permanent;
  raze {[x]
    t:x`startTime; tP:x`restore; s:stormy t; hv:x[`level]=`HV;
    e0:t+mn $[s;360;$[hv;180;240]];
    arr:t+mn $[hv;$[s;150+first 1?240;50+first 1?40];40+first 1?40];
    e1:tP+mn $[s;neg 60+first 1?300;-45+first 1?90];
    e1:(arr+0D00:30)|e1;
    r:([] time:(t+mn 10+first 1?6;arr); incidentId:2#x`incidentId; depot:2#x`depot; etr:(e0;e1); reason:`initial`crew_on_site);
    if[(e1<tP)&arr<tP; r,:([] time:enlist (arr+0D00:05)|e1-0D00:10; incidentId:x`incidentId; depot:x`depot; etr:tP+mn -20+first 1?80; reason:`revised)];
    select from r where time<tP}each inc};

welfare:{[C;P;R;CR]
  ci:select incidentId, mpan, secondary, offTime, onTime, durationMin from R`ci where durationMin>=30;
  ci:ej[`mpan;ci;select mpan, medDep, phone, carerPhone, contactPref, story:name=`$"Doreen Prothero" from P];
  ci:ci lj `secondary xkey select secondary, depot from C;
  ci:`offTime xasc ci;
  doorcrews:exec crew by depot from CR where company=`MPN, kind in `overhead`faultRestoration;
  W:(); G:();
  i:0;
  while[i<count ci;
    x:ci i; t0:x`offTime; t1:x`onTime; s:stormy t0; ag:`$"WEL",pad[2] 1+first 1?12;
    $[x`medDep;
      [t:t0+mn $[x`story;160;$[s;90+floor first expn[1;100];8+floor first expn[1;15]]];
       reached:0b; a:0; out:`;
       while[(not reached)&(a<3)&t<t1;
         a+:1;
         reached:$[x`story;0b;(first 1?1f)<0.72];
         out:$[reached;first 1?`has_backup_battery`has_backup_battery`generator_requested`generator_requested`moving_to_family`ok_no_help`ok_no_help`hospital_advised;
               $[x`story;`number_not_recognised;`no_answer]];
         W,:enlist `time`mpan`depot`incidentId`channel`attempt`outcome`staff!(t;x`mpan;x`depot;x`incidentId;`call;a;out;ag);
         if[not reached; t+:mn $[s;45+first 1?45;20+first 1?20]]];
       if[(not reached)&t<t1;
         $[not null x`carerPhone;
           [a+:1; out:`carer_will_attend;
            W,:enlist `time`mpan`depot`incidentId`channel`attempt`outcome`staff!(t+0D00:05;x`mpan;x`depot;x`incidentId;`carer_call;a;out;ag)];
           [a+:1; t:$[x`story;t0+mn 580;t+mn $[s;180+first 1?200;45+first 1?60]];
            if[t<t1;
              out:$[x`story;`generator_requested;first 1?`has_backup_battery`generator_requested`moving_to_family`ok_no_help];
              W,:enlist `time`mpan`depot`incidentId`channel`attempt`outcome`staff!(t;x`mpan;x`depot;x`incidentId;`door_knock;a;out;first 1?doorcrews x`depot)]]]];
       if[out=`generator_requested;
         dep:t+mn $[x`story;90;$[s;90+first 1?120;60+first 1?60]];
         if[dep<t1; G,:enlist `mpan`incidentId`secondary`depot`requested`deployed`removed`kva!(x`mpan;x`incidentId;x`secondary;x`depot;t;dep;t1+0D00:30;7.5)]]];
      [if[x[`durationMin]>=45;
         W,:enlist `time`mpan`depot`incidentId`channel`attempt`outcome`staff!(t0+mn 15+first 1?10;x`mpan;x`depot;x`incidentId;`text;1;`text_sent;`AUTO)];
       if[s&x[`durationMin]>=360;
         t:t0+mn 240+first 1?240;
         if[t<t1;
           out:$[(first 1?1f)<0.65;first 1?`ok_no_help`ok_no_help`food_van_info`moving_to_family`hot_meal_requested;`no_answer];
           W,:enlist `time`mpan`depot`incidentId`channel`attempt`outcome`staff!(t;x`mpan;x`depot;x`incidentId;`call;2;out;ag)]]]];
    i+:1];
  W:`time xasc W;
  G:`requested xasc G;
  gid:`$"GEN_",/:pad[4] each 1+til count G;
  G:update genId:gid from G;
  `welfare`generators!(W;G)};

/ calls to 105, the national power cut number, as this DNO's contact centre took them
calls:{[C;R;days]
  ci:select incidentId, mpan, secondary, offTime, onTime, durationMin from R`ci where durationMin>=20;
  ci:ci lj `secondary xkey select secondary, sector, depot, mounting from C;
  n:count ci; s:stormy ci`offTime;
  ci:select from ci where (n?1f)<?[s;0.09;0.05];
  n:count ci; s:stormy ci`offTime;
  ci:update time:offTime+mn 2+floor expn[n;25] from ci;
  ci:select from ci where time<onTime;
  n:count ci; s:stormy ci`time;
  wait:`int$?[s;180+expn[n;480];10+expn[n;45]];
  ab:wait>`int$expn[n;600];
  r:([] time:ci`time; mpan:?[(n?1f)<0.75;ci`mpan;`]; sector:ci`sector; depot:ci`depot;
    reason:?[(ci[`mounting]=`pole)&s&(n?1f)<0.06;`dangerous_wires_down;?[(n?1f)<0.1;`etr_request;`power_cut]];
    waitSec:wait; handledSec:?[ab;0i;`int$90+n?300]; abandoned:ab);
  / complaints: flickering lights and tripping inverters on Fenside Rise in sunny September, dim lights
  / on Calder Meadows in the cold snap
  fr:select mpan, sector, depot from C where estate=`$"Fenside Rise";
  fd:days where days within 2026.09.01 2026.09.30;
  if[count fd;
    k:14; x:fr k?count fr;
    r,:([] time:(k?fd)+0D11+mn k?240; mpan:x`mpan; sector:x`sector; depot:x`depot; reason:`voltage_complaint;
      waitSec:`int$10+expn[k;40]; handledSec:`int$300+k?400; abandoned:0b)];
  cm:select mpan, sector, depot from C where estate=`$"Calder Meadows";
  cd:days where days within 2026.11.24 2026.11.27;
  if[count cd;
    k:9; x:cm k?count cm;
    r,:([] time:(k?cd)+0D17:20+mn k?150; mpan:x`mpan; sector:x`sector; depot:x`depot; reason:`voltage_complaint;
      waitSec:`int$10+expn[k;40]; handledSec:`int$300+k?400; abandoned:0b)];
  / everything else: registering for the PSR, a new connection, a tree near a line
  k:12*count days; x:C k?count C;
  r,:([] time:(k?days)+0D08+mn k?600; mpan:x`mpan; sector:x`sector; depot:x`depot;
    reason:k?`psr_registration`general_enquiry`general_enquiry`tree_near_line`new_connection;
    waitSec:`int$10+expn[k;50]; handledSec:`int$120+k?500; abandoned:0b);
  r:`time xasc r;
  cid:`$"CALL_",/:pad[6] each 1+til count r;
  update callId:cid from r};

/ the sectors each incident took off supply, for the public: how many customers, nothing about who
incidentareas:{[C;R]
  ci:R[`ci] lj `secondary xkey select secondary, sector from C;
  select depot:first depot, customersAffected:count i, firstOff:min offTime, lastOn:max onTime by incidentId, sector from ci};

/ work orders: fault repairs, the vegetation programme and the storm clear-up, inspections, civils
workorders:{[N;R;CR;days]
  inc:select from (R[`inc] lj select restore:max time by incidentId from R`stg) where kind=`permanent;
  inc:inc lj `hvFeeder xkey select hvFeeder, circuit from N`hv;
  own:exec crew by depot,kind from CR where company=`MPN;
  n:count inc; s:stormy inc`startTime;
  crew:{[own;d;l;c] first 1?own (d;$[l=`LV;`faultRestoration;c=`underground;`cable;`overhead])}[own]'[inc`depot;inc`level;inc`circuit];
  cost:?[inc[`level]=`LV;600+n?3400f;?[inc[`circuit]=`underground;7000+n?13000f;?[s;6000+n?19000f;3000+n?9000f]]];
  f:([] raised:inc[`startTime]+0D00:05; depot:inc`depot; primary:inc`primary; hvFeeder:inc`hvFeeder; secondary:inc`faultSecondary;
    incidentId:inc`incidentId; kind:?[inc[`level]=`LV;`lv_fault;`fault_repair]; company:`MPN; crew:crew; priority:`P1;
    due:`date$inc`startTime; started:inc[`startTime]+mn 40+n?60; completed:inc`restore; costGbp:r2 cost;
    notes:?[inc[`cause]=`tree;n#enlist "tree in line";?[inc[`cause]=`third_party;n#enlist "third party damage - cost recovery";n#enlist ""]]);
  / the vegetation programme: every overhead feeder cut back on a cycle, by contractors
  hv:select from N[`hv] where circuit in `overhead`mixed;
  veg:exec crew by depot from CR where kind=`vegetation;
  co:exec first company by depot from CR where kind=`vegetation;
  m:count hv;
  rd:first[days]+m?60;
  v:([] raised:rd+0D08+mn m?480; depot:hv`depot; primary:hv`primary; hvFeeder:hv`hvFeeder; secondary:`;
    incidentId:`; kind:`vegetation; company:co hv`depot; crew:{first 1?x}each veg hv`depot; priority:`P3;
    due:rd+45; started:0Np; completed:0Np; costGbp:r2 hv[`lengthKm]*120+m?160f; notes:m#enlist "");
  late:(m?1f)<0.15; open:(m?1f)<0.06;
  v:update started:raised+`timespan$1D*`int$(due-`date$raised)*0.6+m?0.3 from v;
  v:update completed:started+0D06+mn m?600 from v;
  v:update started:started+?[late;1D*10+m?25;0D], completed:completed+?[late;1D*10+m?25;0D] from v;
  v:update completed:0Np from v where open;
  / the story: Brackenford's tree feeder, cut back four days after the storm brought it down
  v:update raised:2026.09.03D08:30, due:2026.10.15, started:2026.11.18D07:30, completed:2026.11.18D16:10,
    notes:enlist "access refused by landowner - rescheduled twice" from v where hvFeeder=STORY`treefeeder;
  / the storm clear-up: every overhead feeder that faulted in the storm walked and cleared
  sf:select from inc where STORMDAY=`date$startTime, level=`HV, circuit<>`underground;
  k:count sf;
  c:([] raised:(STORMDAY+1)+0D08+mn k?120; depot:sf`depot; primary:sf`primary; hvFeeder:sf`hvFeeder; secondary:`;
    incidentId:sf`incidentId; kind:`storm_clearance; company:co sf`depot; crew:{first 1?x}each veg sf`depot; priority:`P2;
    due:STORMDAY+15; started:(STORMDAY+2)+mn k?(6*1440); completed:0Np; costGbp:r2 2500+k?6000f; notes:k#enlist "");
  c:update completed:started+0D08+mn k?900 from c;
  c:update completed:0Np from c where (k?1f)<0.3;
  / inspections, and a civils job reinstating the cable trench in Denholt
  pr:N`prim; j:count pr;
  ins:([] raised:first[days]+(j?count days)+0D09; depot:pr`depot; primary:pr`primary; hvFeeder:`; secondary:`;
    incidentId:`; kind:`inspection; company:`MPN; crew:{first 1?x}each own each (pr`depot),'`overhead;
    priority:`P4; due:first[days]+90; started:0Np; completed:0Np; costGbp:r2 j#450f; notes:j#enlist "");
  ins:update started:raised+1D, completed:raised+1D+0D03 from ins;
  w:`raised xasc f,v,c,ins;
  den:select from inc where hvFeeder=`DEN_P2_F04, cause=`third_party;
  if[count den;
    w,:([] raised:enlist 2026.10.22D09:00; depot:`DENHOLT; primary:`DEN_P2; hvFeeder:`DEN_P2_F04; secondary:`;
      incidentId:first den`incidentId; kind:`civils; company:`PylonCivils; crew:`DEN_CIV1; priority:`P2; due:2026.11.05;
      started:2026.10.27D08:00; completed:2026.11.03D15:30; costGbp:18450f; notes:enlist "reinstate footway after cable repair - recharge to developer")];
  e:ENDT days;
  w:update completed:0Np from w where completed>e;
  w:update started:0Np from w where started>e;
  w:select from w where raised<e;
  w:update status:?[not null completed;`complete;?[due<`date$e;`overdue;?[null started;`open;`in_progress]]] from w;
  w:`raised xasc w;
  w:update notes:{$[10h=type x;x;""]} each notes from w;      / always a string, if an empty one
  ids:wo'[w`raised;1+til count w];
  w:update woId:ids from w;
  `woId xcols w};

/ what SCADA saw: breakers tripping, reclosing and locking out, and the switching that restored them
scadaevents:{[N;R]
  inc:select from R`inc where level=`HV;
  p:select from inc where kind=`permanent; t:select from inc where kind=`transient;
  cb:{`$string[x],"_CB"};
  e:([] time:(p`startTime)+\:0D00:00:00 0D00:00:03 0D00:00:18 0D00:00:40;
    hvFeeder:4#'p`hvFeeder; event:(count p)#enlist `TRIP`AR_FAIL`AR_FAIL`LOCKOUT; incidentId:4#'p`incidentId);
  e:ungroup e;
  e,:ungroup ([] time:(t`startTime)+\:0D00:00:00 0D00:00:20; hvFeeder:2#'t`hvFeeder; event:(count t)#enlist `TRIP`AR_SUCCESS; incidentId:2#'t`incidentId);
  st:select from R[`stg] where incidentId in p`incidentId;
  st:select time:min time by incidentId, method from st;
  st:0!st lj `incidentId xkey select incidentId, hvFeeder from p;
  e,:select time, hvFeeder, event:(`remote`manual`repair!`REMOTE_CLOSE`NOP_CLOSE`CB_CLOSE) method, incidentId from st;
  e:e lj `hvFeeder xkey select hvFeeder, primary, depot from N`hv;
  e:update device:cb each hvFeeder, reading:0n from e;
  `time xasc `time`depot`primary`hvFeeder`device`event`reading`incidentId xcols e};

/ ------------------------------------------------------------------ the load model: every customer, every half hour
/ kW by half-hour slot (0 is 00:00-00:30): a household, a weekend household, a business
DOMP:0.32 0.28 0.25 0.24 0.23 0.23 0.23 0.24 0.25 0.27 0.30 0.36 0.48 0.62 0.70 0.66 0.55 0.48 0.45 0.44,
     0.44 0.45 0.47 0.48 0.47 0.45 0.44 0.45 0.48 0.52 0.58 0.68 0.82 0.98 1.12 1.20 1.18 1.08 0.96 0.86,
     0.78 0.72 0.66 0.60 0.53 0.46 0.40 0.35;
WEP:0.34 0.30 0.27 0.25 0.24 0.24 0.24 0.24 0.25 0.26 0.28 0.30 0.34 0.40 0.50 0.62 0.72 0.76 0.74 0.70,
     0.66 0.64 0.62 0.60 0.58 0.56 0.55 0.56 0.58 0.62 0.68 0.78 0.92 1.04 1.12 1.16 1.12 1.04 0.94 0.86,
     0.80 0.74 0.68 0.62 0.55 0.48 0.42 0.37;
NDP:(14#0.9),(4#2.2),(18#4.6),(4#2.4),8#1.0;
HPSHAPE:(12#0.7),(6#1.5),(16#0.9),(12#1.35),2#0.8;

ctx:{[N;C;W]
  sec:N`sec; n:count C;
  si:sec[`secondary]?C`secondary;
  / LV impedance: long rural LV runs and two new estates on thin cable see the largest swings
  z:?[sec[`mounting]=`pole;1.3;1f];
  z:@[z;where sec[`hvFeeder] in STORY`overloadfeeders;:;2.2];
  z:@[z;where sec[`secondary]=STORY`pvsub;:;2.4];
  `n`L`CI`SL`dep`dom`scale`ev`evening`hp`kwp`smart`si`fi`z`eol`pf`C`W`N`bizkw!(
    n; n*48; raze 48#'til n; (n*48)#til 48;
    (DEPOTS`depot)?C`depot; C[`customerType]=`domestic; C`kwScale; C`ev;
    (n?1f)<?[C[`estate]=`$"Calder Meadows";0.68;0.35]; C`heatPump; C`pvKwp; C`smartMeter; si;
    N[`hv;`hvFeeder]?C`hvFeeder; z; neg 4*n?1f; 0.95+(count N`hv)?0.03; C; W; N; ?[C[`mounting]=`pole;0.6;2.5])};

/ the half-hourly weather a day needs: temperature by depot and slot, cloud by depot
dayweather:{[W;d]
  w:select tempC:avg tempC, cloud:avg cloud by depot, slot:`long$(time.minute)div 30 from W where date=d;
  t:exec tempC by depot from w; c:exec avg cloud by depot from w;
  `t`c!(raze t DEPOTS`depot;c DEPOTS`depot)};

/ the fraction of each customer's half hour with supply, from the interruptions that day
onfraction:{[x;CIx;d]
  d0:`timestamp$d;
  r:select ci:x[`C;`mpan]?mpan, a:0|(offTime-d0)%0D00:01, b:1440&(onTime-d0)%0D00:01 from CIx where offTime<d0+1D, onTime>d0;
  if[0=count r; :x[`L]#1f];
  r:update s0:floor a%30, s1:floor (b-0.001)%30 from r;
  r:ungroup update s:s0+til each 1+s1-s0 from r;
  r:update off:(0|(b&30+30*s)-a|30*s)%30 from r;
  r:0!select off:1f&sum off by k:s+48*ci from r;
  f:x[`L]#1f; f[r`k]:1f-r`off; f};

loadday:{[x;d]
  L:x`L; CI:x`CI; SL:x`SL;
  dw:dayweather[x`W;d];
  we:(d mod 7) in 0 1;                                         / Saturday and Sunday
  doy:d-2026.09.01;
  base:?[x[`dom] CI;(DOMP;WEP)[we] SL;?[we;0.45;1f]*NDP SL]*x[`scale] CI;
  base*:?[x[`dom] CI;1f;x[`bizkw] CI];                         / a farm shop on a pole, an office on a ground-mount
  temp:dw[`t] SL+48*x[`dep] CI;
  base*:1+0.015*0f|15-temp;                                     / lights, kettles and plug-in heaters as it cools
  hp:?[x[`hp] CI;0.2*(0f|16-temp)*HPSHAPE SL;0f];
  / EV charging: some plug in on arriving home, most charge overnight on a cheap tariff
  ch:where x[`ev]&(x[`n]?1f)<0.45;
  ev:L#0f;
  if[count ch;
    k:count ch; eve:x[`evening] ch;
    st:?[eve;34+k?4;1+k?3]; du:?[eve;4+k?3;6+k?3];
    ix:raze (48*ch)+st+til each du;
    ev[ix]:7f];
  / solar: the day shortens and the sun lowers through the autumn; cloud cuts it
  up:6.3+1.4*doy%90; dn:19.9-3.6*doy%90; pk:0.72-0.42*doy%90;
  h:0.25+SL%2f;
  sol:?[(h>up)&h<dn;pk*sin pi*(h-up)%dn-up;0f];
  pv:x[`kwp][CI]*sol*1-0.75*dw[`c] x[`dep] CI;
  on:onfraction[x;x[`CIX];d];
  noise:exp 0.22*nrm L;
  dem:on*(base*noise)+hp+ev;
  pv*:on;                                                       / inverters disconnect when the network does
  `net`load`pv`on`temp!(dem-pv;dem;pv;on;temp)};

/ ------------------------------------------------------------------ the heavy tables, a day at a time
STDMVA:7.5 10 12 15 18 20 24 30 38f;
VHIGH:253f; VLOW:216.2f;                                / the statutory LV range: 230V +10% -6%

/ firm capacity: the smallest standard rating with headroom over the evening peak; Calder Meadows'
/ was right for the town it was built for, and is about 12% short of the estate's cold-snap evenings
firmcap:{[x;days]
  pr:x[`N;`hv;`primary] x`fi;
  pk:{[x;pr;d] exec max mw by primary from select mw:sum net%960 by primary:pr x[`CI], slot:x`SL from ([] net:loadday[x;d]`net)}[x;pr];
  nd:$[2026.11.18 in days;2026.11.18;days 0]; cd:$[2026.11.25 in days;2026.11.25;nd];
  a:pk nd; b:pk cd;
  f:{[a;b] first STDMVA where STDMVA>=(1.3*a)|1.12*b}'[a;b];
  f[STORY`overload]:0.5*floor 2*b[STORY`overload]%1.12;
  f};

day:{[x;dir;d]
  D:loadday[x;d];
  CI:x`CI; SL:x`SL; net:D`net; on:D`on;
  ts:(`timestamp$d)+0D00:30*til 48;
  sec:x[`N;`sec]; ns:count sec; hv:x[`N;`hv]; nf:count hv;
  / LV voltage: each secondary's busbar, then down the street to each meter
  sk:SL+48*x[`si] CI;
  secnet:@[(ns*48)#0f;sk;+;net];
  ratio:secnet%raze 48#'0.95*sec`ratingKva;
  vsec:242.5+(raze 48#'x`z)*((-9f*0f|ratio)+14f*0f|neg ratio);
  vsec+:raze 48#'0.6*nrm ns;
  v:vsec[sk]+(x[`eol] CI)*0f|ratio sk;
  v+:0.6*nrm count v;
  v:?[on>0.5;v;0n];
  / smart meters: half-hourly import, export and average voltage - personal data, kept raw
  w:where x[`smart] CI;
  sm:([] time:ts SL w; mpan:x[`C;`mpan] CI w; importKwh:`real$r3 0.5*0f|net w; exportKwh:`real$r3 0.5*0f|neg net w;
    avgVoltage:`real$r1 v w);
  (hsym `$dir,"/",string[d],"/smartmeter/") set .Q.en[hsym `$dir] update `p#mpan from sm;
  / the privacy-safe view: per secondary and half hour, only where at least five meters report
  / a meter with no supply does not report
  ag:select meters:count i, importKwh:sum importKwh, exportKwh:sum exportKwh, voltageMin:min avgVoltage,
    voltageAvg:avg avgVoltage, voltageMax:max avgVoltage by k from ([] k:sk w; importKwh:sm`importKwh; exportKwh:sm`exportKwh; avgVoltage:sm`avgVoltage)
    where not null avgVoltage;
  ag:0!ag;
  ag:update secondary:sec[`secondary] k div 48, depot:sec[`depot] k div 48, time:ts k mod 48 from ag;
  ag:select time, secondary, depot, meters, importKwh:`real$r3 importKwh, exportKwh:`real$r3 exportKwh,
    voltageMin:`real$r1 voltageMin, voltageAvg:`real$r1 voltageAvg, voltageMax:`real$r1 voltageMax from ag where meters>=5;
  ag:`secondary`time xasc ag;
  (hsym `$dir,"/",string[d],"/lvmonitor/") set .Q.en[hsym `$dir] update `p#secondary from ag;
  / LV alarms: a secondary whose meters left the statutory range
  sx:0!select vmax:max avgVoltage, vmin:min avgVoltage, tmax:first time where avgVoltage=max avgVoltage,
    tmin:first time where avgVoltage=min avgVoltage by secondary:sec[`secondary] (x`si) CI w from sm;
  al:select time:tmax, secondary, event:`VOLTAGE_HIGH, reading:`float$vmax, primary:` from sx where vmax>VHIGH;
  al,:select time:tmin, secondary, event:`VOLTAGE_LOW, reading:`float$vmin, primary:` from sx where vmin<VLOW;
  / SCADA: each HV feeder's breaker at its primary, minute by minute
  fk:SL+48*x[`fi] CI;
  fnet:1.03*@[(nf*48)#0f;fk;+;net]%1000;
  m:til 1440; s0:0|47&(m-15) div 30; s1:47&s0+1; wt:(0f|(m-15) mod 30)%30;
  wt:?[m<15;0f;wt];
  fi:raze 1440#'til nf;
  mw:(fnet (48*fi)+(nf*1440)#s0)*(1-(nf*1440)#wt);
  mw+:(fnet (48*fi)+(nf*1440)#s1)*(nf*1440)#wt;
  mw*:1+0.012*nrm count mw;
  tm:(`timestamp$d)+0D00:01*(nf*1440)#m;
  op:x[`OPEN];
  cl:(count tm)#1b;
  cl:{[op;fi;tm;hv;cl;i] o:op i; j:where (fi=hv[`hvFeeder]?o`hvFeeder)&(tm>=o`a)&tm<o`b; @[cl;j;:;0b]}[op;fi;tm;hv]/[cl;til count op];
  mw:?[cl;mw;0f];
  pf:x[`pf] fi;
  mvar:mw*tan acos pf;
  kv:11.05+(0.06*nrm count mw)-0.15*mw%(hv[`ratingA] fi)*sqrt[3]*11%1000;
  amps:?[cl;1000*sqrt[(mw*mw)+mvar*mvar]%sqrt[3]*kv;0f];
  sc:([] time:tm; hvFeeder:hv[`hvFeeder] fi; primary:hv[`primary] fi; depot:hv[`depot] fi; mw:`real$r3 mw; mvar:`real$r3 mvar;
    amps:`real$r1 amps; kv:`real$r3 kv; breakerClosed:cl);
  (hsym `$dir,"/",string[d],"/scada/") set .Q.en[hsym `$dir] update `p#hvFeeder from sc;
  / the primary transformers: total load, and the tap changer holding the 11kV busbar up
  pl:0!select mw:sum mw, mvar:sum mvar by primary, time from sc;
  pl:update mva:sqrt (mw*mw)+mvar*mvar from pl;
  pl:pl lj `primary xkey select primary, depot, firmMva from x[`N;`prim];
  amb:dayweather[x`W;d]`t;
  pl:update ambient:amb ((DEPOTS`depot)?depot)*48+(`long$time.minute) div 30 from pl;
  pl:update tapPos:`short$9+floor 6*mva%firmMva from pl;
  pl:update topOilC:ambient+{[k] 0.01 ema k}38*(0.5*mva%firmMva) xexp 1.6 by primary from pl;
  pl:`primary`time xasc pl;
  pr:select time, primary, depot, mw:`real$r3 mw, mvar:`real$r3 mvar, mva:`real$r3 mva, tapPos, topOilC:`real$r1 topOilC from pl;
  (hsym `$dir,"/",string[d],"/primaryload/") set .Q.en[hsym `$dir] update `p#primary from pr;
  / N-1 alarms: a primary loaded past what one transformer could carry alone
  fx:0!select time:first time, reading:max mva%firmMva by primary from pl where mva>firmMva;
  al:al,select time, secondary:`, event:`FIRM_EXCEEDED, reading, primary from fx;
  al:update primary:(sec[`primary] sec[`secondary]?secondary)^primary from al;
  al};

/ ------------------------------------------------------------------ the build
/ a table partitioned by date, written a day at a time; tc is the column that dates each row
savebyday:{[dir;name;t;tc;sortc]
  t:update date:`date$t tc from t;
  {[dir;name;sortc;t;d]
    x:delete date from select from t where date=d;
    if[count sortc; x:sortc xasc x];
    (hsym `$dir,"/",string[d],"/",string[name],"/") set .Q.en[hsym `$dir] x}[dir;name;sortc;t] each distinct t`date;
  };

build:{[dir;scale]
  say "building the ",string[scale]," gridops HDB in ",dir;
  system"S 42";
  system"rm -rf '",dir,"'"; system"mkdir -p '",dir,"'";
  sc:SCALES scale; days:sc`days;
  N:network sc; C:customers N; P:psr C;
  W:weather[N`dep;days];
  F:faults[N;W]; R:restore[N;W;F;C]; P:storycustomer[C;P;R];
  CR:crews N`dep;
  say string[count C]," customers, ",string[count R`inc]," incidents, ",string[count R`ci]," customer interruptions";
  x:ctx[N;C;W]; x[`CIX]:R`ci;
  f:firmcap[x;days];
  N[`prim]:update firmMva:f primary from N`prim;
  x[`N]:N;
  EV:scadaevents[N;R];
  / when each feeder's breaker was open: from its lockout to the first close at the primary
  op:select a:first time by incidentId, hvFeeder from EV where event=`TRIP, incidentId in exec incidentId from R[`inc] where kind=`permanent;
  op:op lj select b:min time by incidentId from EV where event in `REMOTE_CLOSE`CB_CLOSE;
  x[`OPEN]:0!op;
  AL:();
  i:0;
  while[i<count days;
    d:days i;
    AL,:day[x;dir;d];
    if[0=i mod 10; say "  ",string[d]];
    i+:1];
  say "the smaller tables";
  / alarms join SCADA's events
  AL:AL lj `secondary xkey select secondary, hvFeeder from N`sec;
  AL:update hvFeeder:` from AL where null secondary;
  AL:AL lj `primary xkey select primary, depot from N`prim;
  AL:update device:?[null secondary;`$(string[primary],\:"_T1");secondary], incidentId:` from AL;
  EV:`time xasc (cols EV)#EV,(cols EV)#AL;
  EV:update device:`$(string[hvFeeder],\:"_NOP") from EV where event=`NOP_CLOSE;
  savebyday[dir;`events;EV;`time;`time];
  savebyday[dir;`weather;delete date from W;`time;`depot`time];
  inc:R`inc;
  savebyday[dir;`incidents;inc;`startTime;`startTime];
  sd:exec incidentId!`date$startTime from inc;
  stg:update d:sd incidentId from R`stg;
  savebyday[dir;`restorations;delete d from update startTime:inc[`startTime] inc[`incidentId]?incidentId from stg;`startTime;`incidentId`time];
  savebyday[dir;`interruptions;R`ci;`offTime;`incidentId`mpan];
  E:etrs R;
  E:update startTime:inc[`startTime] inc[`incidentId]?incidentId from E;
  savebyday[dir;`etrs;E;`startTime;`incidentId`time];
  A:0!incidentareas[C;R];
  A:update startTime:inc[`startTime] inc[`incidentId]?incidentId from A;
  savebyday[dir;`incidentareas;A;`startTime;`incidentId`sector];
  WF:welfare[C;P;R;CR];
  savebyday[dir;`welfare;WF`welfare;`time;`time];
  savebyday[dir;`generators;WF`generators;`requested;`requested];
  savebyday[dir;`calls;calls[C;R;days];`time;`time];
  savebyday[dir;`workorders;workorders[N;R;CR;days];`raised;`raised];
  / reference tables
  {[dir;n;t] (hsym `$dir,"/",string[n],"/") set .Q.en[hsym `$dir] t}[dir]'[`depots`primaries`hvfeeders`secondaries`customers`psr`crews;
    (select depot, code, town:`$town, area:`$area, character, lat, lon from N`dep;N`prim;N`hv;N`sec;
     delete kwScale from C;P;CR)];
  / every partition holds every table, empty where a day had none
  .Q.chk hsym `$dir;
  say "done: ",dir;
  };

if[count .z.x;
  a:.Q.opt .z.x;
  dir:first .z.x;
  if[dir like "-*"; -2"usage: q mkhdb.q DIR [-scale small|full]"; exit 1];
  build[dir;$[`scale in key a;`$first a`scale;`full]];
  exit 0];
