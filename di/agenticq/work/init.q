/ di.agenticq.work - each user's workspace: results saved as files, where any tool can read them
/   write[root;u;folder;name;v;receipt;formats]   write result v, and its receipt beside it
/   list[root;u;folder]                          what is in a folder
/   load1[root;u;path]                           a saved result, read back
/   remove[root;u;path]                          delete a file
/ A workspace is root/<user>/, made on first save, readable only by this process's account. Its
/ folders and files are named from a fixed set of characters - no "..", no absolute path - and a
/ path is resolved, symbolic links and all, and refused unless it is still inside the user's
/ folder. A result is written as q binary (name.qdat), the copy check reads and its receipt's
/ hash describes, and optionally as csv, json or parquet for other tools; name.receipt.json holds
/ the receipt, so the file's provenance travels with it. Who may save at all is the policy's
/ decision (qsp's exportgroup): the caller checks it before calling write

api:use`di.qsp.api;

/ ------------------------------------------------------------------ names and paths

namechars:.Q.an,"-.";
maxdepth:5;

okname:{[n]
  if[not 10h=type n;:0b];
  if[(count n)within 1 100;:(first[n] in .Q.an)and(all n in namechars)and 0=count n ss ".."];
  :0b;
  };

/ folder f, "" or names separated by /, as its names; signals if any is not a name
parts:{[f]
  if[0=count f;:()];
  p:"/" vs f;
  p:p where 0<count each p;
  if[maxdepth<count p;'"agenticq: a folder is at most ",string[maxdepth]," deep"];
  if[not all okname each p;'"agenticq: a file or folder name is letters, digits, _, - and ., and does not start with . or -: ",f];
  :p;
  };

real:{[p]
  r:@[{first system"realpath '",x,"' 2>/dev/null"};p;""];
  if[count r;:r];
  t:@[{first system"readlink '",x,"' 2>/dev/null"};p;""];
  if[count t;:$["/"=first t;.z.s t;.z.s[((last where p="/")#p),"/",t]]];
  i:where p="/";
  if[0=count i;:p];
  k:last i;
  :$[k=0;p;.z.s[k#p],k _ p];
  };

userdir:{[root;u]
  if[null root;'"agenticq: workspaces are not configured (workspaceroot)"];
  if[not okname string u;'"agenticq: this user cannot have a workspace: ",string u];
  d:(1_string hsym root),"/",string u;
  if[()~key hsym`$d;system"mkdir -p '",d,"' && chmod 700 '",d,"'"];
  :d;
  };

/ the full path of relative path p in u's workspace, checked to stay inside it
within1:{[root;u;p]
  d:userdir[root;u];
  ps:parts p;
  f:$[count ps;d,"/","/" sv ps;d];
  rd:real d;
  rf:real f;
  if[not (rd~rf)or(rd,"/")~(1+count rd)#rf;'"agenticq: that path is outside your workspace"];
  :f;
  };

/ ------------------------------------------------------------------ saving

/ the formats a result can be written in. parquet needs KDB-X's parquet module
formats:`qdat`csv`json`parquet;
pq:@[{use x};`kx.pq;{(::)}];

writeone:{[f;fmt;v]
  t:$[99h=type v;$[98h=type key v;0!v;v];v];
  if[fmt=`qdat;(hsym`$f,".qdat") set v;:f,".qdat"];
  if[fmt=`csv;
    if[not 98h=type t;'"agenticq: only a table can be saved as csv"];
    (hsym`$f,".csv") 0: "," 0: t;
    :f,".csv"];
  if[fmt=`json;(hsym`$f,".json") 0: enlist api.encode[`json;t];:f,".json"];
  if[fmt=`parquet;
    if[(::)~pq;'"agenticq: parquet needs KDB-X's parquet module (kx.pq), which is not available"];
    if[not 98h=type t;'"agenticq: only a table can be saved as parquet"];
    pq[`write][f,".parquet";t];
    :f,".parquet"];
  '"agenticq: no format ",string fmt;
  };

write:{[root;u;folder;name;v;r;fmts]
  / write result v, whose receipt is r, as name in folder of u's workspace, in fmts (qdat is always
  / written). Returns the files written, relative to the workspace
  if[not okname name;'"agenticq: a file name is letters, digits, _, - and ., and does not start with . or -: ",name];
  fmts:distinct `qdat,(),fmts;
  if[count bad:fmts except formats;'"agenticq: no format ",", " sv string bad];
  dir:within1[root;u;folder];
  if[()~key hsym`$dir;system"mkdir -p '",dir,"'"];
  f:within1[root;u;$[count folder;folder,"/";""],name];
  w:writeone[f;;v] each fmts;
  (hsym`$f,".receipt.json") 0: enlist api.encode[`json;r];
  base:userdir[root;u],"/";
  :{[base;x] (count base)_x}[base] each w,enlist f,".receipt.json";
  };

/ ------------------------------------------------------------------ reading

list:{[root;u;folder]
  d:within1[root;u;folder];
  if[()~key hsym`$d;:([]name:();kind:`symbol$();bytes:`long$();modified:`timestamp$())];
  fs:key hsym`$d;
  fs:fs where not (string fs) like ".*";
  if[0=count fs;:([]name:();kind:`symbol$();bytes:`long$();modified:`timestamp$())];
  p:{[d;f] d,"/",string f}[d] each fs;
  isdir:`boolean${[p] 11h=type key hsym`$p} each p;
  sz:`long${[p] @[hcount;hsym`$p;0]} each p;
  tm:`timestamp${[p] "P"$first system"date -u -r '",p,"' +%Y.%m.%dD%H:%M:%S"} each p;
  :([]name:string fs;kind:?[isdir;`folder;`file];bytes:?[isdir;0;sz];modified:tm);
  };

/ the size in bytes of the saved result at path, as load1 would find it
size1:{[root;u;path]
  if[not path like "*.qdat";path,:".qdat"];
  f:within1[root;u;path];
  :$[()~key hsym`$f;0N;hcount hsym`$f];
  };
load1:{[root;u;path]
  / a saved result: the .qdat file at path (with or without the extension)
  if[not path like "*.qdat";path,:".qdat"];
  f:within1[root;u;path];
  if[()~key hsym`$f;'"agenticq: no saved result ",path];
  :get hsym`$f;
  };

/ the receipt saved beside path, as JSON text, or "" when there is none
receipttext:{[root;u;path]
  b:$[path like "*.qdat";-5_path;path];
  f:within1[root;u;b,".receipt.json"];
  :$[()~key hsym`$f;"";raze read0 hsym`$f];
  };

/ the bytes of file path, for download
bytes:{[root;u;path]
  f:within1[root;u;path];
  if[()~key hsym`$f;'"agenticq: no file ",path];
  if[11h=type key hsym`$f;'"agenticq: ",path," is a folder"];
  :read1 hsym`$f;
  };

remove:{[root;u;path]
  f:within1[root;u;path];
  if[()~key hsym`$f;'"agenticq: no file ",path];
  if[11h=type key hsym`$f;'"agenticq: remove deletes files, not folders"];
  hdel hsym`$f;
  :path;
  };

/ delete every file in every workspace older than ttl
purge:{[root;ttl]
  if[null root;:0];
  if[ttl=0Wn;:0];
  m:1|`long$ttl%0D00:01;
  :count system"find '",(1_string hsym root),"' -type f -mmin +",string[m]," -print -delete";
  };

export:([write;list;load1;size1;receipttext;bytes;remove;purge;okname;formats]);
