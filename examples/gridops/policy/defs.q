/ the q gridops' policy names: who works where, and the data's clock. Loaded before the policy.
/ field staff, and the depot each is based at: a crew sees its own depot's network and customers
fieldstaff:([] user:`crew_ash`crew_brk`crew_cal; depot:`ASHMERE`BRACKENFORD`CALDERWICK);
depotof:{[u] exec depot from fieldstaff where user=u};
/ contractors' staff, the company each works for, and where that company holds contracts
contractorstaff:([] user:enlist`greenline1; company:enlist`Greenline);
contracts:([] company:`Greenline`Greenline`Greenline`ArborWest`ArborWest`PylonCivils`PylonCivils`PylonCivils`PylonCivils`PylonCivils;
  depot:`ASHMERE`BRACKENFORD`EASTWOLD`CALDERWICK`DENHOLT`ASHMERE`BRACKENFORD`CALDERWICK`DENHOLT`EASTWOLD);
companyof:{[u] exec company from contractorstaff where user=u};
contractordepots:{[u] exec distinct depot from contracts where company in companyof u};
/ the data ends at midnight on 2026.11.30: that is its "now", for the public line's delay
gridclock:{[] 2026.11.30D23:59:59};
