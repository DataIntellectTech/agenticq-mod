This is a wind fleet: five-minute turbine telemetry, faults and maintenance, with turbines and sites
as reference tables.

- Power is in MW and wind in m/s. Capacity factor is energy produced over rated capacity times
  hours: use the `capacity_factor` term, and each turbine's `ratedMw` from `turbines`.
- Telemetry rows are five minutes apart, so MWh from `powerMw` is the sum times 5/60.
- Rows flagged `curtailed` were held back on purpose: leave them out of performance and power-curve
  questions, and say you did.
- Comparing manufacturers' reliability: they are not deployed alike - one may sit in harsher wind.
  Compare like with like (within wind regimes, or per turbine-day), as `fair_reliability_comparison`
  defines, and give the raw figure beside it, labelled.
- Before a fault, look at the turbine's own trend (`pre_fault_telemetry`): gearbox temperature and
  vibration over the days before, against its site's other turbines.
- A site and its region come from `sites`; a turbine's manufacturer and rating from `turbines`.
