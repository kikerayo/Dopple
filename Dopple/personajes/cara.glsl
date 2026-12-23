
layout(location=0) in vec3 aP; layout(location=1) in vec3 aN; layout(location=2) in vec2 aT;
out vec3 vW,vN,vL,vLN; void main(){ vW=vL=aP; vN=vLN=aN; gl_Position=vec4(aT.x*2.-1.,1.-aT.y*2.,0.,1.); }
//--- color

uniform sampler2DShadow uSh; uniform mat4 uLVP;
float shadow(vec3 w, float nl){
  vec4 q=uLVP*vec4(w,1); vec3 c=q.xyz*.5+.5; if(c.z>1.||any(lessThan(c.xy,vec2(0)))||any(greaterThan(c.xy,vec2(1)))) return 1.;
  c.z-=mix(.0045,.0012,nl); float s=0.;
  for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++) s+=texture(uSh,c+vec3(vec2(x,y)*1.3/2048.,0));
  return s/9.;
}

in vec3 vW,vN,vL,vLN; out vec4 o;
uniform vec3 uCol,uCol2,uEye,uSun,uSunC,uSky,uGnd,uAcc,uIris,uIris2,uBrow; uniform vec2 uGrad,uEP,uES,uEk; uniform vec4 uTr; // uTr: giro del ojo; alto, ángulo y grosor de ceja
uniform float uAl,uSoft; uniform float uGloss,uGlow,uTime,uFlip,uBeat,uPsy; float gEye=0.,gPup=.17; uniform int uDeco,uFace,uEyeT; // uEyeT: -1 los de siempre, 0 Sona, 1 Girl, 2 Boy
 uniform float uF[10],uX[8]; float gA=1.; uniform sampler2D uArt;
const vec3 HC=vec3(0,1.475,.004);
float aa(float d){ float w=max(fwidth(d),1e-5); return 1.-smoothstep(-w,w,d); }
float seg(vec2 p,vec2 a,vec2 b){ vec2 q=p-a,r=b-a; return length(q-r*clamp(dot(q,r)/dot(r,r),0.,1.)); }
float elp(vec2 p,vec2 r){ float k=length(p/r); return (k-1.)*min(r.x,r.y)*max(k,.5)/max(length(p/(r*r))*min(r.x,r.y),.5); }
float star(vec2 p,float r){ float a=atan(p.x,p.y); float s=6.28318/5.; a=mod(a+s*.5,s)-s*.5; vec2 q=length(p)*vec2(cos(a),abs(sin(a)));
  vec2 e=vec2(r*.45*cos(s*.5),r*.45*sin(s*.5))-vec2(r,0); vec2 n=normalize(vec2(e.y,-e.x)); return -dot(q-vec2(r,0),n)*sign(-n.x)*1.; }

// caras de manga: uX = ojo de su izquierda, ojo de su derecha, boca, colorete, lágrimas, sudor, vena, susto. A 0, la cara de siempre
float arco(vec2 p,float h,float a){ float y=p.y-h*(1.-2.*p.x*p.x), k=-4.*h*p.x; return max(abs(y)/sqrt(1.+k*k)-.13,abs(p.x)-a); }
void simOjo(inout vec3 c,vec2 q,float s,float k,vec3 ink){ // q: hacia fuera y arriba, en anchos de ojo
  int n=int(k+.5); float w=.13;
  if(n==1) c=mix(c,ink,aa((seg(q,vec2(-.85,0),vec2(.85,0))-w)*s));
  else if(n==2) c=mix(c,ink,aa(arco(q,.42,.92)*s));
  else if(n==3) c=mix(c,ink,aa(arco(q,-.36,.92)*s));
  else if(n==4) c=mix(c,ink,aa((min(seg(q,vec2(.75,.62),vec2(-.65,0)),seg(q,vec2(.75,-.62),vec2(-.65,0)))-w)*s));
  else if(n==5) c=mix(c,ink,aa((min(seg(q,vec2(-.62,.62),vec2(.62,-.62)),seg(q,vec2(-.62,-.62),vec2(.62,.62)))-w)*s));
  else if(n==6){ vec2 u=vec2(abs(q.x),q.y+.80)/1.35; float d=u.x+u.y>1.?length(u-vec2(.25,.75))-.35355:min(length(u-vec2(0,1.)),length(u-.5*max(u.x+u.y,0.)))*sign(u.x-u.y); d*=1.35;
    c=mix(c,ink,aa((d-.10)*s)); c=mix(c,vec3(1.,.24,.42),aa(d*s)); c=mix(c,vec3(1.),aa(elp(q-vec2(-.38,.34),vec2(.17,.13))*s)); }
  else if(n==7){ float d=star(q*vec2(1,1),1.12); c=mix(c,ink,aa((d-.10)*s)); c=mix(c,vec3(1.,.82,.22),aa(d*s)); }
  else if(n==8) c=mix(c,ink,aa(elp(q,vec2(.30,.38))*s));
  else if(n==9){ float d=length(q)-.86; c=mix(c,ink,aa((d-.12)*s)); c=mix(c,vec3(1.),aa(d*s)); c=mix(c,ink,aa((length(q)-.17)*s)); }
  else if(n==10){ float r=length(q), a=atan(q.y,q.x)/6.2831853; float d=abs(fract(r*2.9-a+.5)-.5)/2.9-.075; c=mix(c,ink,aa(max(d,r-.92)*s)); }
  else if(n==11){ float d=max(abs(q.x)-.42,max(q.y-.1,-1.75-q.y)); c=mix(c,vec3(.45,.78,1.),aa(d*s)); c=mix(c,vec3(.85,.95,1.),aa((abs(q.x+.12)-.09)*s)*aa(d*s)); c=mix(c,ink,aa((seg(q,vec2(-.85,.12),vec2(.85,.12))-w)*s)); }
  else if(n==12){ float d=max(length(q)-.86,q.y-.12); c=mix(c,vec3(1.),aa(d*s)); c=mix(c,ink,aa(max(length(q-vec2(0,-.12))-.40,q.y-.1)*s)); c=mix(c,ink,aa((abs(length(q)-.86)-.05)*s)*step(q.y,.1)); c=mix(c,ink,aa((seg(q,vec2(-.95,.12),vec2(.95,.12))-w)*s)); }
}
void simBoca(inout vec3 c,vec2 q,float k,vec3 ink){ // q: en medias bocas
  int n=int(k+.5); float w=.10, s=.021;
  if(n==1){ float x=abs(q.x), y=-.42*sin(3.14159*min(x,1.)), g=-1.32*cos(3.14159*x); c=mix(c,ink,aa(max(abs(q.y-y)/sqrt(1.+g*g)-w,x-1.02)*s)); }
  else if(n==2){ float t=q.y-.35, d=max(t,elp(vec2(q.x,min(t,0.)),vec2(1.12,1.45))); vec3 b=vec3(.42,.07,.14); b=mix(b,vec3(.97,.45,.50),aa(elp(q-vec2(0,-1.02),vec2(.70,.48))*s)); b=mix(b,vec3(1.),aa((.10-q.y)*s));
    c=mix(c,ink,aa((d-w)*s)); c=mix(c,b,aa(d*s)); }
  else if(n==3){ vec2 u=vec2(q.x,abs(q.y)-.30); float d=abs(length(u)-.30); d=u.x<0.?min(length(u-vec2(0,.30)),length(u-vec2(0,-.30))):d; c=mix(c,ink,aa((d-w)*s)); }
  else if(n==4){ float d=max(elp(q-vec2(.18,-.30),vec2(.36,.62)),q.y+.10+.0*q.x); c=mix(c,ink,aa((d-w)*s)); c=mix(c,vec3(1.,.50,.56),aa(d*s)); c=mix(c,ink*.5+vec3(.4,.1,.15),aa((seg(q,vec2(.18,-.15),vec2(.18,-.45))-.035)*s)); c=mix(c,ink,aa(max(abs(q.y+.12-.28*q.x*q.x)-w,abs(q.x)-1.)*s)); }
  else if(n==5){ float g=1.0*cos(q.x*7.); c=mix(c,ink,aa(max(abs(q.y-.15*sin(q.x*7.))/sqrt(1.+g*g)-w,abs(q.x)-1.12)*s)); }
  else if(n==6){ float y=.40*q.x*q.x-.2; vec2 u=q-vec2(.42,-.13); float d=max(max(abs(u.x)*1.9+(-u.y)*.85-.36,u.y),-.5-u.y); c=mix(c,ink,aa((d-.07)*s)); c=mix(c,vec3(1.),aa(d*s)); c=mix(c,ink,aa(max(abs(q.y-y)-w,abs(q.x)-1.)*s)); }
  else if(n==7){ float d=elp(q,vec2(.34,.44)); c=mix(c,ink,aa((d-w)*s)); c=mix(c,vec3(.62,.16,.24),aa(d*s)); }
  else if(n==8) c=mix(c,ink,aa((seg(q,vec2(-.75,0),vec2(.75,0))-w)*s));
  else if(n==9) c=mix(c,ink,aa(max(abs(q.y+.55*q.x*q.x-.2)/sqrt(1.+1.21*q.x*q.x)-w,abs(q.x)-.95)*s));
  else if(n==10){ vec2 u=abs(q)-vec2(.95,.38); float d=length(max(u,0.))+min(max(u.x,u.y),0.)-.10; c=mix(c,ink,aa((d-w)*s)); vec3 b=mix(vec3(1.),ink,aa((abs(q.y)-.035)*s)); b=mix(b,ink,aa((abs(fract(q.x*2.1+.5)-.5)/2.1-.03)*s)); c=mix(c,b,aa(d*s)); }
}
void extras(inout vec3 c,vec2 p,vec2 b,vec3 ink){
  float e=max(uES.x,.024), ax=abs(p.x); vec2 q=vec2(ax-uEP.x,p.y-uEP.y)/e;
  if(uX[3]>.01){ float d=length((q-vec2(.55,-1.45))/vec2(.95,.55)); c=mix(c,vec3(1.,.42,.48),smoothstep(1.,.25,d)*.75*uX[3]); for(int i=0;i<3;i++) c=mix(c,vec3(.93,.22,.34),aa((seg(q,vec2(.20+.34*float(i),-1.62),vec2(.34+.34*float(i),-1.30))-.045)*e)*step(.6,uX[3])); }
  if(uX[4]>.5){ vec2 u=q-vec2(.45,-1.35); float d=elp(u,vec2(.30,.36)); d=min(d,max(abs(u.x)*1.5+u.y*.75-.52,-u.y)); c=mix(c,vec3(.20,.42,.80),aa((d-.07)*e)); c=mix(c,vec3(.50,.82,1.),aa(d*e)); c=mix(c,vec3(1.),aa(elp(u-vec2(-.1,-.08),vec2(.08,.11))*e)); }
  if(uX[5]>.5){ vec2 u=vec2(p.x-uEP.x,p.y-uEP.y)/e-vec2(1.15,.75); float d=elp(u,vec2(.30,.36)); d=min(d,max(abs(u.x)*1.5+u.y*.62-.50,-u.y)); c=mix(c,vec3(.20,.42,.80),aa((d-.08)*e)); c=mix(c,vec3(.55,.85,1.),aa(d*e)); }
  if(uX[7]>.01){ float y=(p.y-uEP.y)/e; c=mix(c,c*vec3(.55,.60,.95),clamp((y+1.4)/3.,0.,1.)*uX[7]*.9); for(int i=0;i<5;i++) c=mix(c,vec3(.25,.28,.55),aa((seg(vec2(p.x/e,y),vec2(-.8+.4*float(i),1.9),vec2(-.8+.4*float(i),.95+.15*mod(float(i),2.)))-.05)*e)*uX[7]); }
  if(uX[6]>.5){ vec2 u=abs(vec2(p.x+uEP.x,p.y-uEP.y)/e-vec2(-.55,1.65)); float d=min(abs(length(u-vec2(.62,.62))-.42),9.); d=max(d,max(u.x,u.y)-.60); c=mix(c,vec3(.90,.10,.16),aa((d-.09)*e)); }
}
void eyeAnime(inout vec3 c, vec2 p, float side, float blink, bool animal){
  vec2 e=vec2(side*uEP.x,uEP.y), q=p-e; q.x*=side; vec2 r=uES, qb=q; q=mat2(cos(uTr.x),-sin(uTr.x),sin(uTr.x),cos(uTr.x))*q;
  float open=1.-blink, happy=clamp(uF[7],0.,1.);
  float top=mix(-.25,1.,open)*r.y, low=-r.y*(1.-.22*happy*open);
  float lidY=mix(top*(1.-.32*pow(abs(q.x/r.x),2.)),r.y*(.30-.62*pow(abs(q.x/r.x),2.)),blink*uF[9]), lowY=low*(1.-.55*pow(abs(q.x/r.x),2.));
  if((side>0.?uX[0]:uX[1])<.5){
  if(open>.12){ float in_=clamp(.5-.5*q.x/r.x,0.,1.); lidY-=r.y*open*(.62*uF[5]*in_+.50*max(-uF[7],0.)*uF[4]*(1.-in_)); } // enfado y pena inclinan el párpado
  float shape=elp(q,r*vec2(1.06,1.04));
  float vis=max(shape,max(q.y-lidY,lowY-q.y));
  if(open>.12){
    vec3 w=mix(vec3(.99,.99,1.),vec3(.72,.74,.90),smoothstep(.1,1.,q.y/r.y));
    if(animal) w=mix(vec3(1.,.97,.9),vec3(.9,.72,.55),smoothstep(.1,1.,q.y/r.y));
    vec2 g=q-vec2(uF[2]*side*r.x*.34,uF[3]*r.y*.26);
    float ir=elp(g,r*vec2(.70,.80));
    vec3 ic=mix(uIris*1.25,uIris2*.55,smoothstep(-.7,.75,g.y/r.y));
    ic+=uIris*.55*smoothstep(.9,.1,length((g+vec2(0,r.y*.42))/(r*vec2(.55,.34))));
    ic=mix(ic,uIris2*.25,smoothstep(-.0050,-.0005,ir));
    ic=mix(ic,vec3(1.,.05,.04)*(1.1-.5*smoothstep(-.5,.9,g.y/r.y)),uPsy); w=mix(w,vec3(.16,.02,.05),uPsy*.8); gEye=max(gEye,aa(ir)*aa(vis)*uPsy);
    float pu=elp(g,r*(1.-.45*uPsy)*(animal?vec2(gPup,.62):vec2(.30,.40)));
    ic=mix(ic,vec3(.04,.03,.10),aa(pu));
    w=mix(w,ic,aa(ir));
    w=mix(w,vec3(1.),aa(length(g-r*vec2(-.24*side,.34))-r.x*.21));
    w=mix(w,vec3(1.),.85*aa(length(g-r*vec2(.26*side,-.36))-r.x*.10));
    c=mix(c,w,aa(vis));
  }
  float wing=smoothstep(.2,1.15,q.x/r.x);
  float ly=q.y-lidY-.0008; float lash=max(abs(ly)-mix(.0016,.0046,smoothstep(-1.1,.6,q.x/r.x))*(animal?.8:1.),abs(q.x)-r.x*1.10);
  if(!animal) lash=min(lash,seg(q,vec2(r.x*.98,lidY*.62),vec2(r.x*1.30,lidY*.62+.0075*open+.001))-.0021*wing);
  c=mix(c,uBrow*.35,aa(lash));
  float lo=max(abs(q.y-lowY)-.0007,abs(q.x)-r.x*.62); c=mix(c,uBrow*.6,.7*aa(lo)*open);
  }
  float by=r.y+.019+.012*uF[4]-.010*uF[5]-.004*blink+uTr.y;
  float tilt=.10+.22*uF[4]-.45*uF[5]; q=qb; q.y-=uTr.z*q.x;
  float bd=seg(q,vec2(-r.x*.75,by-tilt*.010-.004*uF[5]),vec2(r.x*.15,by+.0055)); bd=min(bd,seg(q,vec2(r.x*.15,by+.0055),vec2(r.x*1.05,by-.001)));
  c=mix(c,uBrow,aa(bd-(animal?.0036:.0024)*uTr.w));
}
void mouth(inout vec3 c, vec2 p, vec2 m, float k){
  if(uX[2]>.5) return;
  float op=uF[6],sm=uF[7],pu=uF[8]; vec2 q=p-m; float w=mix(.019+.011*max(sm,0.),.0085,pu)*k;
  float h=(op*.029+pu*.004)*k; float t=clamp(q.x/w,-1.,1.);
  float corner=sm*.0075*k*(t*t-.35);
  if(op>.07||pu>.25){
    float up=corner+h*.30*(1.-t*t), dn=corner-h*(.95)*sqrt(max(0.,1.-t*t))-.0010;
    float d=max(max(q.y-up,dn-q.y),abs(q.x)-w);
    vec3 in_=vec3(.36,.07,.13); in_=mix(in_,vec3(.95,.42,.48),aa(elp(q-vec2(0,-h*.92),vec2(w*.72,h*.50+.0005))));
    in_=mix(in_,vec3(1),aa(max(up-.0045*k-q.y,abs(q.x)-w*.72))*smoothstep(.15,.4,op));
    c=mix(c,uBrow*.35,aa(d-.0016)); c=mix(c,in_,aa(d));
  } else c=mix(c,uBrow*.40+vec3(.12,0,0),aa(max(abs(q.y-corner)-.0014*k,abs(q.x)-w)));
}
// cara dibujada por @NosiaDelia: cuatro capas de 512x608 (párpado, blanco, iris y ceja)
vec4 art(int k, vec2 px, vec2 gx, vec2 gy){ if(px.x<2.||px.y<2.||px.x>510.||px.y>606.) return vec4(0); vec2 T=vec2(2048.,608.); return textureGrad(uArt,(px+vec2(512*k,0))/T,gx/T*.75,gy/T*.75); }
void eyeArt(inout vec3 c, vec2 p, float side, float blink){
  if((side>0.?uX[0]:uX[1])>.5) return;
  vec2 s=.000150*uES/vec2(.029,.039); vec2 q=p-vec2(side*uEP.x,uEP.y); q.x*=side; q=mat2(cos(uTr.x),-sin(uTr.x),sin(uTr.x),cos(uTr.x))*q;
  vec2 gx=dFdx(p)/s, gy=dFdy(p)/s; vec2 px=vec2(188.+q.x/s.x,342.-q.y/s.y); vec2 t=vec2((px.x-188.)/190.,0);
  float open=1.-blink, in_=clamp(.5-.5*t.x,0.,1.);
  if(open>.24){
    float o_=clamp(open*(1.-.42*uF[5]*in_-.30*max(-uF[7],0.)*max(uF[4],0.)*(1.-in_))-.10*max(uF[7],0.)*uF[6],.22,1.);
    vec2 ps=vec2(px.x,535.-(535.-px.y)/o_), gs=vec2(1.,1./o_);
    vec4 w=art(1,ps,gx*gs,gy*gs); vec4 i=art(2,px-vec2(uF[2]*side*30.,-uF[3]*26.),gx,gy);
    float tint=(max(max(i.r,i.g),i.b)-min(min(i.r,i.g),i.b))/max(max(max(i.r,i.g),i.b),.01), v=max(max(i.r,i.g),i.b); // el lila sigue el color elegido en el editor
    vec3 hue=uIris/max(max(uIris.r,uIris.g),uIris.b); if(uEyeT>0) hue=mix(uIris,hue,.35);
    i.rgb=mix(i.rgb,v*mix(vec3(1),hue,clamp(tint/.39,0.,uEyeT>0?1.:1.4)),smoothstep(.02,.08,tint));
    i.rgb=mix(i.rgb,i.a*vec3(1.,.05,.04)*(.25+.75*v),uPsy); gEye=max(gEye,i.a*w.a*uPsy*.7);
    c=mix(c,mix(w.rgb/max(w.a,.01),vec3(.16,.02,.05),uPsy*.8),w.a); c=c*(1.-i.a*w.a)+i.rgb*w.a;
    vec4 l=art(0,ps,gx*gs,gy*gs); c=c*(1.-l.a)+l.rgb;
  } else { // cerrado: el mismo trazo, hacia abajo al parpadear y hacia arriba si está feliz
    float up=max(uF[9],smoothstep(.45,.75,uF[7])), k=mix(1.,-1.,step(.5,up)); float cy=455.+k*42.*(1.-t.x*t.x)-20.*k;
    float d=max(abs(px.y-cy)/sqrt(1.+.2*t.x*t.x)-mix(9.,15.,smoothstep(-1.,.6,t.x)),abs(px.x-196.)-168.);
    for(int j=0;j<(uEyeT==2?0:uEyeT==1?2:3);j++){ float x=318.+22.*float(j), tx=(x-188.)/190., y=455.+k*42.*(1.-tx*tx)-20.*k; d=min(d,seg(px,vec2(x,y),vec2(x+30.,y+(k>0.?26.:-6.)-8.*float(j)))-5.); }
    c=mix(c,vec3(.02,.01,.02),aa(d));
  }
}
void browArt(inout vec3 c, vec2 p, float side, float blink, float al){
  vec2 s=.000150*uES/vec2(.029,.039); vec2 q=p-vec2(side*uEP.x,uEP.y); q.x*=side; vec2 gx=dFdx(p)/s, gy=dFdy(p)/s;
  q.y-=uTr.z*q.x+uTr.y; vec2 b=vec2(q.x,q.y-(.0405+.010*uF[4]-.007*uF[5]-.003*blink)); float an=.62*uF[5]-.14*uF[4]+.10; b=mat2(cos(an),-sin(an),sin(an),cos(an))*b;
  vec4 w=art(3,vec2(225.+b.x/s.x*1.12,120.-b.y/s.y*1.5),gx*vec2(1.12,1.5),gy*vec2(1.12,1.5)); c=mix(c,vec3(.02,.01,.02),min(1.,w.a*uTr.w)*al);
}
void mouthArt(inout vec3 c, vec2 p, vec2 m){ // sonrisa de línea y boca rosa en forma de U
  if(uX[2]>.5) return;
  float op=uF[6],sm=uF[7],pu=uF[8]; vec2 q=p-m; vec3 ink=vec3(.02,.01,.02);
  if(op>.07||pu>.25){
    float w=mix(.0165+.0055*max(sm,0.),.0085,pu), h=.005+op*.024+pu*.004; float t=clamp(q.x/w,-1.,1.); float top=.0045+.0016*(1.-t*t)-.006*max(-sm,0.)*t*t;
    float d=max(q.y-top,(length(vec2(pow(abs(q.x/w),1.25),max(top-q.y,0.)/h))-1.)*min(w,h)*.8);
    c=mix(c,ink,aa(d-.0011)); c=mix(c,vec3(1.,.635,.635),aa(d+.0004));
  } else { float w=.0165+.006*max(sm,0.), t=q.x/w; float y=mix(.0045,.0085,max(sm,0.))*(sm<-.1?sm*1.4:1.)*(abs(t)*t*t-.45); c=mix(c,ink,aa(max(abs(q.y-y)-.00105,abs(q.x)-w))); }
}
float h1(float x){ return fract(sin(x*127.1+3.7)*43758.5453); }
float franjas(float x,float n){ float v=x*n, i=floor(v), f=fract(v), w=clamp(fwidth(v)*.7,.12,.5); return mix(mix(h1(i),h1(i+1.),smoothstep(1.-w,1.,f)),.5,smoothstep(.6,1.6,fwidth(v))); }
vec4 tira(float x){ // color y opacidad según lo lejos que está del centro
  float a=franjas(x,13.), b=franjas(x+.37,34.), d=franjas(x+.11,71.), v=a*.5+b*.32+d*.18;
  vec3 c=mix(vec3(.45,.30,.72),vec3(.77,.64,.95),smoothstep(.22,.55,v)); c=mix(c,vec3(1.,.95,.99),smoothstep(.55,.80,v)); c=mix(c,vec3(.93,.66,.90),.45*smoothstep(.55,.95,b));
  float al=mix(.42,.96,smoothstep(.20,.70,a*.55+b*.45)); al*=1.-.86*smoothstep(.020,.010,abs(x-.63)); al*=1.-.55*smoothstep(.012,.006,abs(x-.86)); // las dos rendijas
  return vec4(c,al*smoothstep(0.,.10,x)*smoothstep(1.,.97,x));
}
void main(){
  vec3 N=normalize(vN), V=normalize(uEye-vW), c=mix(uCol2,uCol,smoothstep(min(uGrad.x,uGrad.y-1e-4),max(uGrad.y,uGrad.x+1e-4),vL.y));
  if(uGrad.x>uGrad.y) c=mix(uCol,uCol2,smoothstep(uGrad.y,uGrad.x,vL.y));
  float glow=uGlow, gloss=uGloss; float ax=abs(vL.x);
  if(uDeco==1){
    float st=min(abs(ax-.415)-.012,abs(ax-.450)-.006); c=mix(c,uAcc,aa(st));
    c=mix(c,vec3(1.,.36,.54),aa(abs(ax-.51)-.022));
    c=mix(c,vec3(.80,.77,.93),aa(max(vL.y-.835,ax-.3)));
    if(vL.z>.02){ c=mix(c,vec3(1.,.36,.54),aa(abs(length(vL.xy-vec2(0,1.115))-.043)-.0045)); c=mix(c,uAcc*.85,aa(star(vL.xy-vec2(0,1.113),.032))); }
  } else if(uDeco==2){
    c=mix(c,vec3(1.,.95,.88),aa(elp(vL.xy-vec2(0,1.02),vec2(.085,.20)))*step(.0,vL.z));
    float z=sin(ax*260.+vL.z*190.)*.006+sin(vL.y*240.+vL.x*200.)*.006;
    c=mix(c,vec3(.29,.165,.20),aa(.43+z-ax)); c=mix(c,vec3(.29,.165,.20),aa(max(vL.y-.24-z,ax-.3)));
  } else if(uDeco==24){ // tirantes de Sona: contorno a los dos lados, hasta el escote
    float y0=vL.z>0.?1.165:1.19; c=mix(c,vec3(.10,.045,.15),aa(max(abs(abs(ax-.080)-.0143)-.0014,y0-.0017-vL.y)));
  } else if(uDeco==22){ // atigrado de Oliver: rayas, pecho y pies blancos
    vec3 dk=c*vec3(.44,.42,.42), w=vec3(.985,.965,.94); float z=sin(vL.x*70.+vL.z*50.)*.35+sin(vL.y*61.+vL.z*83.)*.25, s=vL.y-.30*ax, f=88., cut=.35;
    if(vL.z<-.13&&ax<.09){ s=atan(vL.y-1.05,vL.z+.20)*.19; f=95.; cut=.1; z*=.3; } else if(ax>.19&&vL.y>1.){ s=ax; f=82.; } else if(vL.y<.80){ s=vL.y; f=80.; }
    c=mix(c,dk,aa((cut-sin(s*f+z))/f)*.85);
    float e=sin(vL.x*190.)*.005+sin(vL.y*150.)*.004; float d=vL.z>0.?elp(vL.xy-vec2(0,1.04),vec2(.082,.23))+e:1.; if(vL.z>-.13) d=min(d,vL.y-.135+e); d=min(d,.485+e-ax);
    c=mix(c,w,aa(d));
  } else if(uDeco==23){ // almohadillas
    vec2 q=vec2(ax,vL.z); float d=elp(q-vec2(.592,.0),vec2(.024,.024)); for(int i=0;i<4;i++){ float zz=.036-.0235*float(i); d=min(d,elp(q-vec2(.672-abs(zz)*.25,zz*1.25),vec2(.011,.0088))); }
    c=mix(c,vec3(.98,.62,.64),aa(d)*step(vLN.y,-.25));
  } else if(uDeco==3){
    float d=1.; if(vL.z>0.&&ax<.14){ d=abs(ax-.075)-.0014; if(vL.y<1.0) d=1.; d=min(d,abs(vL.y-1.095)-.0014); }
    if(vL.y>1.36) d=abs(vL.z+.030)-.0014; c=mix(c,vec3(.30,.34,.46),aa(d));
    c=mix(c,uAcc*.9,aa(max(abs(ax-.262)-.007,abs(vL.y-1.22)-.06)));
  } else if(uDeco==4){
    c*=.93+.09*sin(atan(vL.x-HC.x,vL.z-HC.z)*26.+vL.y*8.);
  } else if(uDeco==5){
    float s=abs(ax-.147)-.006; c=mix(c,uAcc*.9,aa(max(s,abs(vL.z)-.02))*step(vL.y,.80));
  }
  else if(uDeco==6){
    c=mix(c,vec3(.95,.93,1.),aa(abs(ax-.512)-.012)); c=mix(c,vec3(.95,.93,1.),aa(max(abs(vL.y-.688)-.004,ax-.3))); c=mix(c,vec3(.75,.15,.37),aa(max(abs(vL.y-.672)-.007,ax-.3)));
    c=mix(c,vec3(.75,.15,.37),aa(max(abs(vL.y-.945)-.012,ax-.2)));
    if(vL.z>0.){ float b=length(vec2(vL.x,mod(vL.y,.045)-.022)); c=mix(c,vec3(.95,.93,1.),aa(max(b-.007,max(vL.y-1.19,.97-vL.y)))); }
  } else if(uDeco==7){
    float op=ax-(.026+max(vL.y-1.02,0.)*.22); if(vL.z>0.){ c=mix(c,vec3(1.,.98,.95),aa(op)); c=mix(c,vec3(1.,.82,.24),aa(abs(op-.006)-.005)); }
    c=mix(c,vec3(1.,.98,.95),aa(max(abs(vL.z)-.014,.17-ax))*step(0.,vL.y-1.225)); c=mix(c,vec3(1.,.82,.24),aa(max(vL.y-.945,ax-.3))); c=mix(c,vec3(1.,.82,.24),aa(abs(ax-.505)-.018));
  } else if(uDeco==8){
    float f=fract(atan(vL.x,vL.z)*32./6.2832); c*=.72+.34*smoothstep(0.,.75,f); c=mix(c,vec3(1.,.98,.95),aa(abs(vL.y-.722)-.006));
  } else if(uDeco==9){ c=mix(c,vec3(1.,.29,.29),aa(abs(vL.y-.535)-.008)); c=mix(c,vec3(1.,.29,.29),aa(abs(vL.y-.508)-.004)); }
  else if(uDeco==10){
    float l=min(abs(ax-.205),abs(ax-.300))-.0035; if(vL.z>0.) l=min(l,max(abs(vL.x-.020)-.0035,ax-.12)); l=min(l,max(abs(vL.y-1.03)-.0035,ax-.2));
    c=mix(c,uAcc,aa(l)); glow=max(glow,aa(l)*1.4); c=mix(c,vec3(.55,.58,.71),aa(.345-vL.x)); 
    float g2=min(abs(fract(vL.x*28.)-.5)/28.,.1)-.0012; if(vL.x>.36) c=mix(c,vec3(.13,.14,.22),aa(g2));
  } else if(uDeco==12||uDeco==16){ // chaleco: ribete cruzado, botones y bolsillos
    vec3 blk=vec3(.11,.095,.15); if(vL.z>0.){ float cx=.030*smoothstep(1.10,1.19,vL.y); float l=abs(vL.x-cx)-.0045; c=mix(c,blk,aa(l));
      vec2 b=vec2(vL.x+.017-cx,mod(vL.y,.062)-.031); c=mix(c,vec3(.72,.42,1.),aa(length(b)-.0065));
      if(uDeco==16){ vec2 k=vec2(ax-.085,vL.y-.850); c=mix(c,blk,aa(max(abs(k.x)-.026,abs(k.y)-.004))); } }
    if(uDeco==16) c=mix(c,blk,aa(vL.y-.770-.012*abs(sin(atan(vL.x,vL.z)*3.)))); else c=mix(c,blk,aa(1.232-vL.y));
  } else if(uDeco==13){ // cuadros
    float an=atan(vL.x,vL.z)*3.2, h=vL.y*20.; float a1=step(.5,fract(an)),b1=step(.5,fract(h)); c*=.75+.42*a1+.42*b1;
    float t1=min(abs(fract(an+.25)-.5)*.11,abs(fract(h+.25)-.5)/20.)-.0011; c=mix(c,vec3(.78,.58,1.),aa(t1)*.8); c=mix(c,vec3(.10,.08,.14),aa(vL.y-.668));
  } else if(uDeco==18){ // vestido de Sona: arcos, puntos y borde crema
    float an=fract(atan(vL.x,vL.z)*2.228)-.5; vec2 k=vec2(an*.066,vL.y-.592); vec3 w=mix(c,vec3(1.),.75);
    c=mix(c,w,aa(abs(length(k*vec2(1.,.42))-.030)-.0016)*step(0.,k.y)); c=mix(c,w,aa(abs(length(k-vec2(0,.096))-.009)-.0014)); c=mix(c,vec3(.99,.94,.87),aa(vL.y-.578));
  } else if(uDeco==19){ if(vL.z>0.){ // parches con greca
      vec2 k=vec2(ax-.094,vL.y-1.588); k=mat2(.985,-.174,.174,.985)*k; vec2 e_=max(abs(k)-vec2(.038,.026),0.); c=mix(c,vec3(.40,.17,.72),aa(length(e_)-.008));
      vec2 m=abs(k-vec2(-.006,0.)); float g=9.; vec2 n=k-vec2(-.006,0.);
      g=min(g,max(abs(max(m.x,m.y)-.024),-(max(abs(n.x-.024)-.006,abs(n.y+.006)-.006)))-.0022); g=max(g,-(max(abs(n.x-.024)-.007,abs(n.y+.008)-.006)));
      float b=abs(max(m.x,m.y)-.013)-.0022; b=max(b,-(max(abs(n.x+.013)-.006,abs(n.y-.004)-.006))); g=min(g,b); g=min(g,max(abs(n.x)-.0022,abs(n.y)-.006)); g=min(g,max(abs(n.y-.0185)-.0060,abs(n.x-.006)-.0022));
      c=mix(c,vec3(1.),aa(g)); }
  } else if(uDeco==21){ // merceditas: empeine blanco y tira
    vec3 w=vec3(1.,.985,.96); float in_=elp(vec2(ax-.087,vL.z-.050),vec2(.031,.052)); float strap=abs(vL.z-.040)-.009; c=mix(c,w,aa(in_)*step(.045,vL.y)*(1.-aa(strap))); c=mix(c,w,aa(.098-vL.y));
  } else if(uDeco==20){ vec3 w=vec3(1.,.98,.94); float y0=vL.z>0.?1.165:1.19; c=mix(c,w,aa(y0-vL.y)); c=mix(c,w,aa(.125-ax)*aa(1.10-vL.y)); c=mix(c,vec3(.93,.84,.74),aa(abs(ax-.212)-.002));
    float ln=max(max(abs(vL.y-y0)-.0017,ax-.118),.0150-abs(ax-.080)); c=mix(c,vec3(.10,.045,.15),aa(ln)); // borde del escote
  } else if(uDeco==25){ // camiseta de Katie: escote y partida de Tetris
    vec3 ink=vec3(.30,.07,.17); if(vL.z>0.){ float y0=1.196+vL.x*vL.x*3.2; c=mix(c,c*vec3(.90,.86,.88),aa(y0-.022-.012*cos(vL.x*32.)-vL.y)); c=mix(c,vec3(1.,.935,.86),aa(y0-vL.y)); c=mix(c,ink,aa(abs(vL.y-y0)-.0015)*step(ax,.12));
      const int T[56]=int[56](0,0,0,0,1,1,0, 0,0,0,0,1,1,2, 3,3,0,0,4,4,2, 3,5,0,0,0,4,6, 5,5,7,7,8,4,6, 5,7,7,8,8,6,6, 9,9,9,9,8,9,9, 9,9,9,0,9,9,9);
      vec2 k=vec2(vL.x,1.146-vL.y)/.0172+vec2(3.5,0.); ivec2 i=ivec2(floor(k)); vec2 f=abs(fract(k)-.5)*.0172; float e=max(f.x,f.y);
      if(i.x>=0&&i.x<7&&i.y>=0&&i.y<8){ int n=T[i.y*7+i.x]; vec3 q=n==1?vec3(.86,.84,.05):n==2?vec3(.05,.80,.80):n==3?vec3(.20):n==4?vec3(.86,.45,.05):n==5?vec3(.82,.03,.05):n==6?vec3(.16,.04,.80):n==7?vec3(.05,.80,.20):n==8?vec3(.87,.74,1.):vec3(.56);
        if(n>0){ c=mix(c,n==8?vec3(.70,.32,.86):q*.62,aa(e-.0083)); c=mix(c,q,aa(e-.0066)); } } }
  } else if(uDeco==26){ // chaqueta de Katie: bandera trans en la manga derecha y lésbica en la izquierda, puños acanalados, costura y flores
    if(ax>.36){ float u=(ax-.398)/.0165; int i=int(floor(u)); vec3 q=vL.x<0.?(i==0||i==4?vec3(.05,.82,1.):i==2?vec3(1.):vec3(1.,.66,.74)):(i==0?vec3(.80,.23,.20):i==1?vec3(.93,.59,.33):i==2?vec3(.95):i==3?vec3(.69,.32,.53):vec3(.62,.17,.41));
      float in_=abs(ax-.43925)-.04125; c=mix(c,q,aa(in_)); c=mix(c,vec3(.24,.19,.38),aa(abs(in_)-.0013)); if(ax>.482) c=mix(vec3(.34,.29,.51),vec3(.16,.13,.23),aa((abs(fract(atan(vL.y-1.225,vL.z)*2.5465)-.5)-.17)*.015)); }
    else if(ax<.22&&vL.z>-.2){ vec3 dk=vec3(.29,.22,.46); c=mix(c,dk,aa(abs(vL.y-1.000-.0035*sin(atan(vL.x,vL.z)*26.))-.0014));
      vec2 k=vec2(ax-.098,vL.y-.925); float t=atan(k.y,k.x); if(vL.z>0.) c=mix(c,dk,aa(abs(length(k)-.0125-.0028*cos(t*5.))-.0016)); vec2 g=vL.xy*24.; vec2 d=fract(g)-.5; c=mix(c,vec3(.80,.76,.92),aa((length(d)-.05)/24.)*step(.72,fract(sin(dot(floor(g),vec2(12.98,78.2)))*437.5))); }
  } else if(uDeco==27){ // falda plisada a rayas
    float an=atan(vL.x,vL.z)*2.8648, f=fract(an); c=mix(c,vec3(.655,.605,.835),aa((abs(f-.5)-.25)*.045)); c*=.94+.08*abs(f*2.-1.); c=mix(c,vec3(.45,.38,.66),aa(abs(vL.y-.566)-.0012)); c=mix(c,vec3(.45,.38,.66),aa(vL.y-.553));
  } else if(uDeco==28){ // orejitas: mitad de cada una en sombra
    float d=ax-.100-(vL.y-1.60)*.45; if(vL.z>0.) c=mix(c,vec3(.82,.33,.51),aa(vL.x<0.?.022-d:-d+.004));
  } else if(uDeco==29){ // botas altas de Katie, con dos rayas, y medias de red por encima
    c=mix(c,vec3(.26,.17,.295),aa(vL.y-.27+.35*(ax-.084))*step(0.,vL.z)+aa(vL.y-.27)*step(vL.z,0.)); vec3 li=vec3(.68,.44,.77); c=mix(c,li,aa(abs(vL.y-.512)-.0062)); c=mix(c,li,aa(abs(vL.y-.490)-.0062));
    if(vL.y>.545){ float an=atan(ax-.084,vL.z)*1.9; vec2 g=vec2(an+vL.y*22.,an-vL.y*22.); vec2 f=abs(fract(g)-.5); c=mix(vec3(.47,.33,.53),vec3(.17,.10,.20),aa((.5-max(f.x,f.y)-.05)/24.)); }
  } else if(uDeco==17){ c=mix(c,vec3(1.),aa(.281-ax));
  } else if(uDeco==14){ c=mix(c,vec3(.13,.11,.17),aa(.470-ax)); c=mix(c,vec3(.52,.24,.80),aa(abs(ax-.466)-.006));
  } else if(uDeco==15){ c=mix(c,vec3(.13,.11,.17),aa(abs(vL.y-.572)-.030)); c=mix(c,vec3(.52,.24,.80),aa(abs(vL.y-.553)-.004));
  } else if(uDeco==11){
    vec3 g=abs(fract(vL*vec3(9.,8.,9.)+vec3(.5,.2,.5))-.5)/8.5; float d=min(g.y,ax<.2?g.x:.1)-.0012; c=mix(c,vec3(.03,.02,.03),aa(d)*.85);
    float hz=step(.5,fract((vL.x+vL.y+vL.z)*22.)); float zone=max(abs(ax-.515)-.022,1.1-vL.y); c=mix(c,mix(vec3(.06,.05,.06),vec3(1.,.66,.10),hz),aa(zone));
    float sc=sin(vL.x*310.+sin(vL.y*77.)*3.)*sin(vL.y*190.+vL.z*140.); c=mix(c,vec3(.62,.52,.52),smoothstep(.93,.99,sc)*.7);
  }
  vec2 fp=(vL-HC).xy; bool front=vL.z-HC.z>.02;
  vec3 bare=c; bool on1=front&&vL.y>1.36;
  bool drawn=uFace==6||(uEyeT>=0&&(uFace==1||uFace==5));
  if(uFace==1||uFace==5||uFace==6){
    float bl=smoothstep(1.,.2,length((vec2(abs(fp.x),fp.y)-vec2(.066,-.053))/vec2(.024,.013)));
    c=mix(c,vec3(1.,.50,.50),bl*((drawn?.12:.30)+.30*max(uF[7],0.)+.55*uF[9]));
    if(drawn){ for(int i=0;i<2;i++){ float s=i==0?1.:-1.; eyeArt(c,fp,s,uF[i]); browArt(c,fp,s,uF[i],1.); } mouthArt(c,fp,vec2(0,-.082)); }
    else { eyeAnime(c,fp,1.,uF[0],false); eyeAnime(c,fp,-1.,uF[1],false); mouth(c,fp,vec2(0,-.077),1.); }
    if(uFace==5&&on1){ // cristales: tinte celeste, dos reflejos y vaho cuando le acarician
      vec2 l=vec2(ax-.054,fp.y+.012); float in_=aa(max(abs(l.x)-.046,abs(l.y)-.036)); float st=l.x*.8+l.y+.022;
      float g=max(aa(abs(st)-.0065),aa(abs(st-.018)-.0025)); c=mix(c,vec3(.62,.90,1.),in_*(.24+.45*g)); c=mix(c,vec3(.93,.97,1.),in_*uF[9]*.62*smoothstep(.040,-.030,l.y)); }
    if(!on1){ c=bare; gEye=0.; }
  } else if(uFace==7){ // las cejas se ven a través del fleco
    browArt(c,fp,1.,uF[0],.8); browArt(c,fp,-1.,uF[1],.8); if(!on1) c=bare;
  } else if(uFace==2){
    vec3 cream=vec3(1.,.95,.88); float z=sin(vL.x*330.)*.0022;
    float d=min(elp(vec2(ax,fp.y)-vec2(.070,-.058),vec2(.092,.050)),elp(fp-vec2(0,-.045),vec2(.050,.046)))+z;
    c=mix(c,cream,aa(d)*smoothstep(-.05,-.03,vL.z)); c=mix(c,cream,aa(elp(vec2(ax,fp.y)-vec2(.050,.062),vec2(.017,.009)))*float(front)*(1.-uF[5]));
    bare=c; eyeAnime(c,fp,1.,uF[0],true); eyeAnime(c,fp,-1.,uF[1],true); mouth(c,fp,vec2(0,-.046),.95);
    if(!front||vLN.z<.05){ c=bare; gEye=0.; }
  } else if(uFace==8){ // gatito: M en la frente, rayas en las mejillas, hocico blanco y pupilas grandes
    vec3 dk=c*vec3(.44,.42,.42), w=vec3(.985,.965,.94); vec2 q=vec2(ax,fp.y); float e=sin(vL.x*330.)*.0016;
    if(front){ c=mix(c,mix(c,w,.45),smoothstep(1.,.75,length((q-vec2(.053,.006))/vec2(.047,.050))));
      float d=min(seg(q,vec2(.009,.066),vec2(.011,.125))-.0042,seg(q,vec2(.030,.064),vec2(.036,.118))-.0050); d=min(d,seg(q,vec2(.056,.066),vec2(.068,.108))-.0045);
      d=min(d,min(seg(q,vec2(.102,.006),vec2(.140,.020))-.0042,seg(q,vec2(.100,-.020),vec2(.142,-.015))-.0045)); d=min(d,seg(q,vec2(.084,-.046),vec2(.130,-.058))-.0042); c=mix(c,dk,aa(d+e)*.85);
      d=min(elp(q-vec2(.022,-.050),vec2(.042,.033)),elp(q-vec2(0,-.082),vec2(.056,.034))); d=min(d,elp(q-vec2(0,-.004),vec2(.0125,.052)))+e; c=mix(c,w,aa(d)*smoothstep(.0,.03,vL.z)); }
    else c=mix(c,dk,aa((.25-sin(ax*150.+sin(vL.y*60.)*.6))/150.)*.85*smoothstep(-.09,-.04,fp.y));
    bare=c; gPup=.40; eyeAnime(c,fp,1.,uF[0],true); eyeAnime(c,fp,-1.,uF[1],true); mouth(c,fp,vec2(0,-.0585),.72);
    if(!front||vLN.z<.05){ c=bare; gEye=0.; }
  } else if(uFace==3&&front){
    vec2 cell=vec2(.0046); vec2 g=(floor(fp/cell)+.5)*cell; float dotm=smoothstep(.0024,.0016,length(fp-g)); float on=0.;
    for(int i=0;i<2;i++){ if(uX[i]>.5) continue; float s=i==0?1.:-1.; float o_=1.-uF[i]; vec2 q=g-vec2(s*uEP.x+uF[2]*.012,uEP.y+uF[3]*.010); q.x*=s; q=mat2(cos(uTr.x),-sin(uTr.x),sin(uTr.x),cos(uTr.x))*q; q.x*=s; q/=uEk;
      float e=o_>.3?length(max(abs(q)-vec2(.011,.019*o_),0.))-.006:abs(q.y-(uF[7]>.3?.010*(1.-pow(q.x/.017,2.)):0.))-.0032+step(.020,abs(q.x));
      if(uF[7]>.55&&o_>.3) e=max(e,-(length(q-vec2(0,-.030))-.022)); if(uF[5]>.35) e=max(e,q.y-(.008+q.x*s*.7)); on=max(on,step(e,0.)); }
    vec2 q=g-vec2(0,-.046); float w=.018+.012*max(uF[7],0.)-.009*uF[8]; float t=q.x/w; float cv=uF[7]*.010*(t*t-.4);
    float e=max(abs(q.y-cv)-.0028-uF[6]*.012*(1.-t*t),abs(q.x)-w); if(uF[6]>.35) e=max(e,-(abs(q.y-cv)-uF[6]*.012*(1.-t*t)+.0028)); if(uX[2]<.5) on=max(on,step(e,0.));
    if(uF[9]>.4){ on=0.; for(int i=0;i<2;i++){ vec2 q=(g-vec2((i==0?1.:-1.)*uEP.x,uEP.y-.004))*(38.-3.*sin(uTime*9.)); q.y-=sqrt(abs(q.x))*.55; on=max(on,step(dot(q,q),.62)); } on=max(on,step(e,0.)); }
    float scan=.85+.15*sin(fp.y*900.-uTime*6.);
    c+=uAcc*.035*dotm; c=mix(c,mix(uAcc,vec3(1),.30),on*dotm); glow=max(glow,on*dotm*2.4*scan);
  }
  else if(uFace==4&&front){
    float ang=.30+.25*uF[5]; float e=9.; for(int i=0;i<2;i++){ if(uX[i]>.5) continue; float s=i==0?1.:-1.; vec2 q=fp-vec2(s*uEP.x+uF[2]*.008,uEP.y+uF[3]*.006); q.x*=s; q/=uEk; q.y-=q.x*mix(ang+uTr.x,-.35,uF[9]);
      float h=mix(.0085,.0014,uF[i])*(1.+.35*uF[4]); e=min(e,max(abs(q.y)-h*(1.-.35*q.x/.034),abs(q.x)-.034)); }
    c=mix(c,vec3(.02,.01,.02),aa(e-.009)); float in_=aa(e); c=mix(c,mix(uAcc,vec3(1.,.75,.5),smoothstep(-.001,-.006,e)),in_); glow=max(glow,in_*2.6); glow=max(glow,exp(-max(e,0.)*140.)*.25);
    vec2 m=fp-vec2(0,-.082); float gap=.006+uF[6]*.020; float zig=(abs(fract(m.x*62.)-.5)-.25)*.016; float t=max(abs(m.y+uF[7]*(-m.x*m.x*3.))-gap-zig*sign(m.y),abs(m.x)-.046); if(uX[2]>.5) t=9.;
    c=mix(c,vec3(.02,.01,.02),aa(t-.003)); float it=aa(t+.0015); c=mix(c,uAcc,it); glow=max(glow,it*(.7+1.6*uF[6]));
  }
  if(uFace>0&&uFace!=7&&front&&vLN.z>.02&&vL.y>1.33&&uX[0]+uX[1]+uX[2]+uX[3]+uX[4]+uX[5]+uX[6]+uX[7]>0.){
    vec2 b=vec2(0,drawn||uFace==4?-.082:uFace==2||uFace==3?-.048:uFace==8?-.062:-.077); vec3 ink=uFace==3||uFace==4?mix(uAcc,vec3(1),.25):vec3(.06,.03,.06);
    float e=max(uES.x,uES.y*.8)*(uFace==3?1.15:1.); extras(c,fp,b,ink);
    for(int i=0;i<2;i++){ float s=i==0?1.:-1.; if(uX[i]>.5) simOjo(c,vec2((fp.x-s*uEP.x)*s,fp.y-uEP.y)/e,e,uX[i],ink); }
    if(uX[2]>.5) simBoca(c,(fp-b)/.021,uX[2],ink);
  }
  if(uDeco==30){ // anillo de Sona: disco plano con franjas finas, de dentro a fuera (idea de Delia)
    float r=(length(vL-vec3(0.,1.58,-.006))-.268)/.084; vec4 k=tira(r); c=k.rgb; gA=k.a; }
  glow=max(glow,gEye*2.8);
  if(uTime>-1.){ o=vec4(clamp(c,0.,1.),.5+.5*gA); return; }
  float nl=dot(N,uSun), sh=shadow(uFlip>.5?vec3(vW.x,-vW.y,vW.z):vW,max(nl,0.));
  sh=mix(sh,1.,uSoft); nl=mix(nl,max(nl,.55),uSoft); // luz suave: casi sin sombras
  if((uFace==1||uFace==5||uFace==6)&&on1) sh=mix(sh,1.,.78); // el pelo y los gorros no parten la cara en sombras duras
  float lit=smoothstep(-.08,.16,nl)*mix(1.,sh,.92); float lit2=smoothstep(.35,.75,nl)*sh; if(drawn&&on1) lit=mix(lit,1.,.55); // cara plana de dibujo
  vec3 amb=mix(uGnd,uSky,N.y*.5+.5); vec3 shade=c*mix(vec3(.62,.54,.86),vec3(1),.18);
  vec3 col=mix(shade*(amb*.95+.12),c*(uSunC*(.80+.14*lit2)+amb*.28),lit);
  float fr=pow(1.-max(dot(N,V),0.),3.2); col+=uAcc*fr*.38*smoothstep(-.6,.5,N.y+.2)+uSky*fr*.35;
  vec3 H=normalize(uSun+V); float sp=pow(max(dot(N,H),0.),mix(18.,90.,gloss)); col+=uSunC*smoothstep(.35,.65,sp)*gloss*.42*lit;
  if(uFace==3) col+=vec3(.5,.7,1.)*.28*smoothstep(.02,.0,abs(N.x*.8+N.y-.62)-.05);
  col+=c*glow*(.85+.25*uBeat);
  o=vec4(col,uFlip>.5?exp(vW.y*2.4):uAl*gA);
}
