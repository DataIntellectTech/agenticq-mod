/ di.agenticq.logs - one line of JSON per event, through KX's logging module (kx.log)
/   ev[level;event;fields]   ev[`info;`call;`user`call`ms!(`alice;`query;12)]
/   setlvl level             trace, debug, info (the default), warn, error or fatal
/ Every module of agenticq that logs uses this one: a module is loaded once, so they share its
/ logger. info and warn go to stdout, error and fatal to stderr; kx.log can add sinks

kl:use`kx.log;
L:kl.createLog[];
L.setfmt`raw;

ev:{[lvl;e;d] L[lvl] .j.j (`time`level`event!(.z.p;lvl;e)),d;};

export:([ev;setlvl:L`setlvl]);
