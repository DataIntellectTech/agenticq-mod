// The cloud is a folded sheet of points suspended in a softer volume. Both
// layers share a 3-D flow field so the illuminated filaments stay in the mist.
const Companion = (() => {
  const vertex = `#version 300 es
  precision highp float;
  layout(location=0) in vec4 seed;
  uniform float time, phase, energy, pulse, gather, burst, muted, light, scale, compact;
  out vec4 tint;
  out float mist;
  mat2 rotate(float a) { return mat2(cos(a),sin(a),-sin(a),cos(a)); }
  void main() {
    float t=time;
    float u=seed.x*6.2831853+phase;
    float v=seed.y*2.-1.;
    float fuzz=seed.z*2.-1.;
    float r=sqrt(max(0.,1.-v*v));
    // An uneven rotating shell. Outlying specks drift faster on interruption.
    vec3 p=vec3(r*cos(u),v,r*sin(u));
    float dust=step(.90,seed.w);
    float drift=sin(3.*u+t*.49+v*4.)*.13+sin(5.*v-2.*u+t*.62)*.1;
    p*=.84+drift+fuzz*(.045+.47*dust);
    p.xy=rotate(.54*sin(p.z*3.+t*.36)+.21*sin(t*.54))*p.xy;
    p.y+=.21*sin(4.1*p.x+1.9*p.z-t*.65)+.11*cos(6.*p.z+2.*p.x+t*.42);
    p.x+=.15*sin(4.3*p.y-2.6*p.z+t*.36);
    p.z+=.19*cos(p.y*5.+t*.37);
    p.yz=rotate(.33*sin(t*.49))*p.yz;
    // Draw the outer material into a vortex during thought.
    float radius=length(p.xy);
    p.xy=rotate(gather*(1.35-radius)*2.7)*p.xy;
    float wave=sin(radius*10.-t*5.6+p.z*1.8);
    p*=1.+.045*sin(t*1.83)+energy*.12+wave*pulse*.08-gather*.27;
    p+=burst*(.34+seed.w*.78)*normalize(p+vec3(.001));
    float perspective=1./(1.-p.z*.17);
    vec2 pos=p.xy*vec2(.61,.565)*perspective;
    pos.y+=.036*sin(t*1.54);
    float fade=1.-smoothstep(.7,.99,max(abs(pos.x),abs(pos.y)));
    gl_Position=vec4(pos,0.,1.);
    float depth=smoothstep(-1.15,1.1,p.z);
    float shine=pow(seed.w,16.);
    float flicker=.75+.25*sin(5.*t+seed.w*638.);
    mist=1.-step(.38,seed.w);
    float size=mix(1.3+depth*1.5+shine*flicker*2.5,25.+14.*seed.z,mist);
    gl_PointSize=max(1.,size*scale);
    float hue=smoothstep(-.97,.85,p.x+.36*p.y+.31*p.z+.22*sin(t*.68));
    vec3 aqua=vec3(.12,.92,1.);
    vec3 violet=vec3(.44,.31,1.);
    vec3 rose=vec3(1.,.35,.92);
    vec3 rgb=mix(mix(aqua,violet,smoothstep(.0,.59,hue)),rose,smoothstep(.62,1.,hue));
    rgb=mix(rgb,vec3(.32,.16,.81)+rgb*.42,light*.84);
    float beam=pow(max(0.,wave),3.)*pulse;
    rgb=mix(rgb,vec3(.87,.98,1.),(.34*depth+.58*shine+.42*beam)*(1.-.74*light));
    rgb=mix(rgb,vec3(.52,.54,.66),muted);
    float opacity=mix(.18+.46*shine,.041,mist);
    opacity*=mix(.36,1.22,depth)*fade*(1.+beam+.25*energy)*(1.-.64*burst)*(1.-.54*muted);
    opacity*=mix(1.,1.55,compact);
    tint=vec4(rgb,opacity);
  }`;
  const fragment = `#version 300 es
  precision highp float;
  in vec4 tint;
  in float mist;
  out vec4 pixel;
  void main(){
    vec2 p=gl_PointCoord*2.-1.;
    float d=dot(p,p);
    float a=tint.a*mix(1.-smoothstep(.05,1.,d),exp(-4.8*d),mist);
    pixel=vec4(tint.rgb*a,a);
  }`;

  const host=document.getElementById("callView");
  const button=document.getElementById("callOrb");
  const canvas=button.querySelector("canvas");
  const reduced=matchMedia("(prefers-reduced-motion: reduce)");
  const count=38000;
  let gl, uniforms, frame, previous, flight;
  let clock=0, phase=0, last=0, target=0, energy=0, pulse=0, gather=0, burst=0, muted=0;

  function init() {
    gl=canvas.getContext("webgl2",{alpha:true, antialias:false, depth:false, powerPreference:"low-power"});
    if(!gl) return false;
    const program=gl.createProgram();
    for(const [type,source] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]) {
      const shader=gl.createShader(type);
      gl.shaderSource(shader,source);
      gl.compileShader(shader);
      gl.attachShader(program,shader);
      gl.deleteShader(shader);
    }
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS)) {
      console.warn("Cloud renderer unavailable",gl.getProgramInfoLog(program));
      gl.deleteProgram(program);
      return false;
    }
    gl.useProgram(program);
    // Stable seeds avoid a jump on graphics context restoration.
    let seed=157;
    const seeds=new Float32Array(count*4);
    for(let i=0;i<seeds.length;i++) {
      seed=(Math.imul(seed,1664525)+1013904223)>>>0;
      seeds[i]=seed/4294967296;
    }
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER,seeds,gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0,4,gl.FLOAT,false,0,0);
    gl.enable(gl.BLEND);
    uniforms={};
    for(const name of ["time","phase","energy","pulse","gather","burst","muted","light","scale","compact"])
      uniforms[name]=gl.getUniformLocation(program,name);
    return true;
  }

  function paint(dt) {
    const compact=host.classList.contains("has-board");
    const state=button.dataset.state;
    const light=document.documentElement.dataset.theme==="light";
    const width=compact?232:880, height=compact?160:512;
    if(canvas.width!==width) {
      canvas.width=width;
      canvas.height=height;
      gl.viewport(0,0,width,height);
    }
    const ease=(x,to,rate)=>reduced.matches?to:x+(to-x)*(1-Math.exp(-rate*dt));
    muted=ease(muted,Number(state==="muted"),6);
    gather=ease(gather,Number(state==="thinking"||state==="connecting"),3.8);
    energy=ease(energy,reduced.matches||muted>.5?0:target,12);
    pulse=ease(pulse,state==="speaking" ? .32+energy*.68 : 0,7);
    burst=reduced.matches?0:burst*Math.exp(-dt*3.7);
    clock+=dt;
    phase+=dt*(.14+.63*gather+.21*energy);
    const values={time:clock,phase,energy,pulse,gather,burst,muted,light,compact,scale:compact ? .52 : 1};
    for(const k in values)gl.uniform1f(uniforms[k],Number(values[k]));
    // Soft additive light in dark mode, pigment over the porcelain theme.
    gl.blendFuncSeparate(gl.ONE,light?gl.ONE_MINUS_SRC_ALPHA:gl.ONE_MINUS_SRC_COLOR,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.drawArrays(gl.POINTS,0,compact?8000:count);
    button.classList.add("rendered");
  }
  function tick(now) {
    if(now-last>=32) {
      paint(Math.min(.08,(now-last)/1000));
      last=now;
    }
    frame=requestAnimationFrame(tick);
  }
  function sync() {
    if(document.hidden||host.classList.contains("hidden")||gl?.isContextLost()) {
      cancelAnimationFrame(frame);
      frame=null;
      previous=null;
      last=0;
      return;
    }
    const where=host.classList.contains("has-board")?host.dataset.dock:"center";
    if(reduced.matches)flight?.cancel();
    if(previous && previous!==where && !reduced.matches) {
      flight?.cancel();
      const area=host.getBoundingClientRect(), box=button.getBoundingClientRect();
      const sign=where==="left"?1:-1;
      const fromCenter=previous==="center", toCenter=where==="center";
      const reserved=parseFloat(getComputedStyle(host).getPropertyValue("--controls-space"));
      const dx=fromCenter ? area.left+area.width/2-box.left-box.width/2
        : sign*(area.width-box.width-reserved-16);
      const dy=fromCenter?-area.height*.5:0;
      button.classList.add("in-flight");
      flight=button.animate([
        toCenter?{opacity:0,transform:"scale(.6)"}:
          {transform:"translate("+dx+"px,"+dy+"px) scale("+(fromCenter?2.5:1)+")"},
        {opacity:1,transform:"none"}
      ],{duration:620,easing:"cubic-bezier(.2,.74,.16,1)"});
      flight.onfinish=flight.oncancel=e=>{
        if(e.target===flight)button.classList.remove("in-flight");
      };
    }
    previous=where;
    if(!uniforms&&!init())return;
    if(reduced.matches) {
      cancelAnimationFrame(frame);
      frame=null;
      paint(0);
    } else if(frame==null)frame=requestAnimationFrame(tick);
  }
  canvas.addEventListener("webglcontextlost",e=>{
    e.preventDefault();
    cancelAnimationFrame(frame);
    button.classList.remove("rendered");
  });
  canvas.addEventListener("webglcontextrestored",()=>{uniforms=null;sync();});
  const watch=new MutationObserver(sync);
  watch.observe(host,{attributes:true,attributeFilter:["class","data-dock"]});
  watch.observe(button,{attributes:true,attributeFilter:["data-state"]});
  watch.observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
  document.addEventListener("visibilitychange",sync);
  reduced.addEventListener("change",sync);
  return {
    level(value){target=Math.min(1,Math.max(0,value));},
    interrupt(){if(!reduced.matches)burst=1;}
  };
})();
