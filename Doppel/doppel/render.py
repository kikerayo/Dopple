"""Dibujo: sombras, toon, contorno, cara por shader, suelo con reflejo, partículas y bloom."""
import ctypes
import math
from pathlib import Path

import cv2
import numpy as np

from . import gl
from .gl import Mesh, Program, Target, Texture

SKIN = """
layout(location=0) in vec3 aP; layout(location=1) in vec3 aN;
layout(location=2) in vec4 aB; layout(location=3) in vec4 aW;
uniform vec4 uB[192]; uniform mat4 uVP;
uniform vec4 uPrenda; uniform vec3 uCentro,uEje; uniform float uAncho; // prenda que se está quitando o poniendo (vestir.py)
void skin(out vec3 p, out vec3 n){
  vec4 a=vec4(0),b=vec4(0),c=vec4(0);
  for(int i=0;i<4;i++){ int k=int(aB[i]+.5)*3; a+=uB[k]*aW[i]; b+=uB[k+1]*aW[i]; c+=uB[k+2]*aW[i]; }
  vec4 q=vec4(aP,1);
  if(uPrenda.w>.5&&aP.y<uPrenda.x){ // el bajo sube y la tela se amontona en pliegues
    float d=uPrenda.x-aP.y,k=clamp(d*5.,0.,1.); q.y=uPrenda.x-d*.10; q.xz*=1.+k*(.10+.05*sin(d*70.+atan(aP.x,aP.z)*3.)); }
  if(uPrenda.w>.5&&abs(aP.x)>.20){ float d=abs(aP.x)-.20; q.x=sign(aP.x)*(.20+d*(1.-.72*uEje.y)); q.yz=vec2(1.225,0)+(q.yz-vec2(1.225,0))*(1.+.10*uEje.y*sin(d*90.)); } // mangas arrugadas
  p=vec3(dot(a,q),dot(b,q),dot(c,q));
  if(uPrenda.w>.5){ p.xz=uEje.xz+(p.xz-uEje.xz)*(1.+vec2(.45,1.3)*uAncho); p.y+=uPrenda.y; p=mix(uCentro,p,uPrenda.z); }
  n=vec3(dot(a.xyz,aN),dot(b.xyz,aN),dot(c.xyz,aN)); float ln=length(n); n=ln>1e-6?n/ln:vec3(0,1,0); // nunca dividir entre cero: en algunas gráficas sale negro y con halo
}
"""
SHADOW_FN = """
uniform sampler2DShadow uSh; uniform mat4 uLVP;
float shadow(vec3 w, float nl){
  vec4 q=uLVP*vec4(w,1); vec3 c=q.xyz*.5+.5; if(c.z>1.||any(lessThan(c.xy,vec2(0)))||any(greaterThan(c.xy,vec2(1)))) return 1.;
  c.z-=mix(.0045,.0012,nl); float s=0.;
  for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++) s+=texture(uSh,c+vec3(vec2(x,y)*1.3/2048.,0));
  return s/9.;
}
"""
VS_BODY = SKIN + """
out vec3 vW,vN,vL,vLN; uniform float uFlip;
void main(){ vec3 p,n; skin(p,n); if(uFlip>.5){p.y=-p.y;n.y=-n.y;} vW=p; vN=n; vL=aP; vLN=aN; gl_Position=uVP*vec4(p,1); }
"""
FS_BODY = SHADOW_FN + """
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
  } else if(uDeco==31||uDeco==32){ // flor y cintas de Sona, con los colores y la línea del dibujo de Nosia
    if(uDeco==31){ const vec2 PT[8]=vec2[](vec2(.01,1),vec2(.67,.74),vec2(1,-.08),vec2(.55,-.84),vec2(-.03,-1),vec2(-.62,-.78),vec2(-.98,-.19),vec2(-.60,.80));
      vec2 q=vL.xy-vec2(0,1.212); float m=-9.,m2=-9.; int k=0; for(int i=0;i<8;i++){ float d=dot(normalize(PT[i]),q); if(d>m){ m2=m; m=d; k=i; } else m2=max(m2,d); }
      c=k%2==0?uCol2:uCol; c=mix(c,vec3(.05,.03,.07),aa((m-m2)-.0007)*step(length(q),.013)); }
    c=mix(c,vec3(.05,.03,.07),smoothstep(.72,.55,vLN.z)); c=mix(c,(uDeco==31?uCol:uCol*.8)*.62,smoothstep(.22,.08,vLN.z)); // línea en el canto; el lado, en sombra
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
"""
VS_LINE = SKIN + """
uniform float uLine; uniform vec2 uRes;
void main(){ vec3 p,n; skin(p,n); vec4 c=uVP*vec4(p,1); vec2 d=(uVP*vec4(n,0)).xy; d=normalize(d*uRes+1e-5);
  float w=clamp(uLine*uRes.y*.0042/c.w,.0,3.4); c.xy+=d*w*2./uRes*c.w; c.z+=.0006*c.w; gl_Position=c; }
"""
FS_LINE = "uniform vec3 uCol; out vec4 o; void main(){ o=vec4(uCol,1); }"
VS_DEPTH = SKIN + "void main(){ vec3 p,n; skin(p,n); gl_Position=uVP*vec4(p,1); }"
VS_QUAD = "out vec2 uv; void main(){ uv=vec2(gl_VertexID&1,gl_VertexID>>1)*2.; gl_Position=vec4(uv*2.-1.,.9999,1); }"
NOISE = """
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y); }
float fbm(vec2 p){ float s=0.,a=.5; for(int i=0;i<4;i++){ s+=a*vn(p); p=p*2.03+7.1; a*=.5; } return s; }
"""
FS_BG = NOISE + """
uniform float uTime; float stars(vec2 p,float k){ vec2 i=floor(p); float r=h21(i); vec2 q=fract(p)-.3-.4*vec2(h21(i+3.),h21(i+8.)); return step(k,r)*smoothstep(.13,.0,length(q))*(.6+.4*sin(uTime*(1.+r*3.)+r*900.)); }
in vec2 uv; out vec4 o; uniform mat4 uIVP; uniform vec3 uEye,uAcc; uniform float uBeat; uniform int uScene; uniform sampler2D uPhoto; uniform vec2 uFit,uPan;
float A(float d){ float w=max(fwidth(d),1e-5); return 1.-smoothstep(-w*.6,w*.6,d); }
float bx(vec2 p,vec2 b){ p=abs(p)-b; return max(p.x,p.y); }
float heart(vec2 p){ p.y-=sqrt(abs(p.x))*.50-.12; return length(p*vec2(1.05,1.25))-.62; }
void main(){
  if(uScene==3){ o=vec4(0,1,0,1); return; }
  if(uScene==9){ vec2 q=.5+(uv-.5)*uFit*.96+uPan; o=vec4(texture(uPhoto,vec2(q.x,1.-q.y)).rgb*.91,1); return; } // foto de tu cuarto
  vec4 f=uIVP*vec4(uv*2.-1.,1,1); vec3 d=normalize(f.xyz/f.w-uEye); float y=d.y; vec2 s=vec2(atan(d.x,-d.z),y); vec3 c;
  if(uScene==0){
    c=mix(vec3(.10,.02,.20),vec3(.015,.012,.06),smoothstep(-.02,.55,y)); c+=vec3(.85,.12,.50)*exp(-abs(y)*9.)*.42;
    vec2 q=(s-vec2(0,.155))*1.75; float r=length(q); float sun=smoothstep(.262,.256,r); float cut=step(.0,sin(q.y*70.+uTime*.8)+.2+q.y*9.);
    vec3 sc=mix(vec3(1.,.10,.52),vec3(1.,.78,.25),smoothstep(-.25,.25,q.y)); c=mix(c,sc*.80,sun*cut); c+=vec3(1.,.2,.5)*.20*exp(-max(r-.25,0.)*7.)*(1.+.3*uBeat);
    float bx=floor(s.x*17.); float bh=.03+.15*h21(vec2(bx,3.))*smoothstep(.16,.55,abs(s.x)); float b=step(y,bh)*step(-.02,y);
    vec2 wq=vec2(s.x*17.*5.,y*150.); float win=step(.62,h21(floor(wq)))*step(.25,fract(wq.x))*step(.3,fract(wq.y));
    c=mix(c,vec3(.03,.015,.08)+win*mix(vec3(.15,.75,1.),vec3(1.,.3,.7),h21(vec2(bx,9.)))*.55,b);
    c+=stars(s*110.,.985)*smoothstep(.12,.5,y)*(1.-sun)*.8*(.6+.4*sin(uTime*2.+s.x*90.));
  } else if(uScene==1){
    c=mix(vec3(.99,.87,.86),vec3(.66,.79,.98),smoothstep(-.1,.75,y));
    float cl=fbm(vec2(s.x*2.2+uTime*.012,y*6.)); c=mix(c,vec3(1.),smoothstep(.48,.72,cl)*.75*smoothstep(.0,.2,y));
    float hill=.05+.045*sin(s.x*3.+1.)+.02*sin(s.x*8.); c=mix(c,vec3(.62,.80,.80),smoothstep(.004,-.004,y-hill)); hill=.015+.035*sin(s.x*4.5+4.); c=mix(c,vec3(.52,.74,.70),smoothstep(.004,-.004,y-hill)); c=mix(c,vec3(.62,.82,.77),smoothstep(.03,-.01,y)*.6);
  } else if(uScene==4){ // cuarto: ventana de noche, estantería, póster y guirnalda de luces
    vec2 q=vec2(mod(s.x+.785,1.571)-.785,y); c=mix(vec3(.84,.76,.92),vec3(.90,.84,.95),step(.5,fract(q.x*26.))); vec2 g=q*24.; g.x+=.5*mod(floor(g.y),2.); c=mix(c,vec3(.93,.72,.86),smoothstep(.05,-.05,heart((fract(g)-.5)*3.6))*.55);
    vec2 w=q-vec2(-.150,.045); c=mix(c,c*.80,A(bx(w-vec2(.004,-.006),vec2(.064,.086)))); c=mix(c,vec3(.93,.90,.95),A(bx(w,vec2(.064,.086)))); vec3 n=mix(vec3(.30,.22,.56),vec3(.09,.09,.30),smoothstep(-.08,.08,w.y))+stars(w*300.,.90)*.8;
    n=mix(n,vec3(1.,.95,.78),A(length(w-vec2(.024,.040))-.017)); n=mix(n,vec3(.10,.09,.30),A(length(w-vec2(.031,.045))-.015)); c=mix(c,n,A(max(bx(w,vec2(.056,.078)),-min(abs(w.x),abs(w.y-.01))+.0022)));
    float cu=max(abs(w.y)-.098,.040+.006*sin(w.y*46.)-.018*smoothstep(-.02,.09,w.y)-abs(w.x)); cu=max(cu,abs(w.x)-.082); c=mix(c,vec3(.93,.52,.72)*(.88+.12*sin(w.x*620.)),A(cu)); c=mix(c,vec3(.62,.44,.58),A(bx(w-vec2(0,.099),vec2(.090,.003))));
    vec2 p=q-vec2(.150,.102); c=mix(c,vec3(.28,.17,.48),A(bx(p,vec2(.040,.046)))); c+=stars(p*420.,.88)*A(bx(p,vec2(.037,.043)))*.5; c=mix(c,vec3(.80,.62,.96),A(length(p)-.017)); float rg=length(mat2(.94,-.34,.34,.94)*p*vec2(1.,3.6)); c=mix(c,vec3(1.,.86,.50),A(abs(rg-.027)-.0028)*(1.-A(length(p)-.017)*step(0.,p.y+p.x*.3)));
    for(int i=0;i<2;i++){ vec2 b=q-vec2(.150,-.010-.072*float(i)); c=mix(c,c*.78,A(bx(b-vec2(.003,-.007),vec2(.062,.004)))); float k=floor((b.x+.058)/.0098), h=.020+.022*h21(vec2(k,float(i)+3.)); vec3 bc=.45+.42*cos(6.28*(h21(vec2(k,float(i)+7.))+vec3(.02,.33,.62))); float on=step(.16,h21(vec2(k*1.7,float(i)+1.)));
      c=mix(c,mix(bc,vec3(.95,.70,.88),.45),on*A(max(max(-b.y,b.y-h),abs(fract((b.x+.058)/.0098)-.5)*.0098-.0044))*step(abs(b.x),.0588)); c=mix(c,vec3(.72,.50,.44),A(bx(b,vec2(.062,.004)))); }
    float gx=q.x*22.; float ly=.178-.016*sin(3.1416*fract(q.x*4.)); c=mix(c,vec3(.45,.36,.52),A(abs(q.y-ly)-.0009)); vec2 lb=vec2((fract(gx)-.5)/22.,q.y-ly+.004); float tw=.75+.25*sin(uTime*2.5+floor(gx)*2.4); vec3 lc=mix(vec3(1.,.82,.45),vec3(1.,.55,.75),step(.5,fract(floor(gx)*.5))); c+=lc*.30*tw*exp(-length(lb)*120.); c=mix(c,mix(lc,vec3(1.),.5),A(length(lb)-.0042));
  } else if(uScene==5){ // cerezos en flor
    c=mix(vec3(.93,.80,.88),vec3(.56,.74,.95),smoothstep(-.02,.42,y)); float cl=fbm(vec2(s.x*3.+uTime*.012,y*9.)); c=mix(c,vec3(.95,.94,.97),smoothstep(.50,.74,cl)*.7);
    float hl=.030+.022*sin(s.x*5.+1.)+.010*sin(s.x*13.); c=mix(c,vec3(.66,.72,.88),A(y-hl-.018)); c=mix(c,vec3(.80,.66,.82),A(y-hl*.8));
    for(int i=0;i<3;i++){ float fi=float(i), per=.62-.10*fi, x=s.x+.17*fi+.31, k=floor(x/per), z=h21(vec2(k,fi+2.)), sc=.60+.20*fi+.15*z; vec2 q=vec2((fract(x/per)-.5)*per-(z-.5)*.10,y)/sc;
      c=mix(c,vec3(.42,.27,.32)*(1.+.12*(2.-fi)),A((abs(q.x-.012*sin(q.y*26.))-.010-.012*smoothstep(.04,-.01,q.y))*sc)*step(q.y,.16)); c=mix(c,vec3(.42,.27,.32),A(max(abs(abs(q.x)-(q.y-.075)*.75)-.005,max(.075-q.y,q.y-.17))*sc));
      float d=9.; for(int j=0;j<7;j++){ float a=float(j)*.897+z*6.; d=min(d,length(q-vec2(.075*cos(a)*1.25,.172+.048*sin(a)))-.050-.012*sin(float(j)*4.)); } d+=.0045*sin(q.x*95.+2.*sin(q.y*40.))*sin(q.y*95.+2.*sin(q.x*40.));
      vec3 pk=mix(vec3(.96,.62,.77),vec3(.98,.83,.91),.30+.40*A((.50-fbm(q*22.+3.)-(q.y-.19)*3.)/40.)+.30*A((.60-fbm(q*22.+3.)-(q.y-.19)*3.)/40.)); c=mix(c,mix(pk,vec3(.90,.78,.90),.32*(2.-fi)*.5),A(d*sc)); }
    for(int i=0;i<4;i++){ float fi=float(i), z=16.-2.6*fi; vec2 q=s*z+vec2(uTime*(.16+.05*fi)+sin(uTime*.7+fi+s.y*7.)*.25,uTime*(.35+.08*fi)); vec2 k=floor(q); float h=h21(k+fi*17.); vec2 f=fract(q)-.5-(vec2(h,h21(k+5.))-.5)*.6; float a=uTime*(1.+h)+h*30.; f=mat2(cos(a),-sin(a),sin(a),cos(a))*f; f.y/=.45+.35*sin(a*1.3); c=mix(c,vec3(.98,.70,.82),step(.45,h)*smoothstep(.088,.066,length(f))*.95); }
  } else if(uScene==6){ // playa al atardecer
    c=mix(vec3(.98,.68,.42),vec3(.93,.46,.55),smoothstep(.0,.13,y)); c=mix(c,vec3(.46,.32,.62),smoothstep(.10,.42,y)); vec2 q=s-vec2(.125,.040); c+=vec3(.9,.45,.15)*.35*exp(-length(q)*9.); c=mix(c,vec3(1.,.90,.62),A(length(q)-.046));
    float cl=fbm(vec2(s.x*3.+uTime*.01,y*22.)); c=mix(c,mix(vec3(.98,.62,.58),vec3(.72,.42,.62),smoothstep(.05,.25,y)),smoothstep(.52,.66,cl)*.75*smoothstep(.015,.05,y));
    float il=.030*sqrt(max(0.,1.-pow((s.x+.21)/.13,2.)))+.034*sqrt(max(0.,1.-pow((s.x-.44)/.15,2.))); c=mix(c,vec3(.45,.27,.46),A(y-il)*step(.0005,il)*step(0.,y));
    for(int i=0;i<2;i++){ vec2 o_=i==0?vec2(-.185,.165):vec2(.40,.205), t=s-o_; float m=i==0?1.:-1.; t.x*=m; float bend=-.045*(1.-smoothstep(-.30,.0,t.y)); c=mix(c,vec3(.24,.13,.27),step(0.,y)*A(abs(t.x-bend)-.0052-.004*smoothstep(-.05,-.25,t.y)+.0008*sin(t.y*300.))*step(t.y,.0));
      float d=9.; for(int j=0;j<8;j++){ float a=-.55+float(j)*.60+.05*sin(uTime*1.1+float(j)); vec2 dr=vec2(cos(a),sin(a)); float l=clamp(dot(t,dr)/.095,0.,1.); vec2 pp=dr*l*.095+vec2(0,-.055*l*l); float wd=.0085*sin(3.1416*min(1.,l*.92+.08))*(.62+.38*step(.35,fract(l*13.))); d=min(d,length(t-pp)-wd); } c=mix(c,vec3(.20,.13,.27),A(d)); }
    for(int i=0;i<3;i++){ vec2 b=s-vec2(-.05+.055*float(i)+.02*sin(uTime*.2),.150+.018*sin(float(i)*2.4)); b.x=abs(b.x); c=mix(c,vec3(.30,.18,.34),A(max(abs(b.y-.010*sin(b.x*190.)*(1.+.3*sin(uTime*5.+float(i))))-.0011,b.x-.0145))); }
  } else if(uScene==7){ // noche de luna sobre un campo de lavanda
    c=mix(vec3(.40,.30,.66),vec3(.07,.07,.24),smoothstep(-.02,.36,y)); float n=fbm(s*vec2(3.,7.)+3.); c+=vec3(.22,.10,.36)*pow(n,2.)*.8; c+=(stars(s*95.,.93)+stars(s*170.+5.,.95)*.6)*vec3(.95,.95,1.)*smoothstep(.02,.12,y);
    vec2 q=s-vec2(.120,.132); float r=length(q); c+=vec3(.55,.50,.75)*.42*exp(-max(r-.05,0.)*17.); vec3 mo=mix(vec3(1.,.97,.86),vec3(.86,.82,.86),smoothstep(.45,.65,fbm(q*34.+2.))); c=mix(c,mo,A(r-.052));
    float ph=fract(uTime*.13); vec2 a=s-vec2(-.05-.30*ph,.22-.10*ph); a=mat2(.949,.316,-.316,.949)*a; c+=vec3(1.,.95,1.)*exp(-abs(a.y)*900.)*smoothstep(.10,.0,a.x)*step(0.,a.x)*smoothstep(0.,.05,ph)*smoothstep(.34,.20,ph);
    float cl=fbm(vec2(s.x*2.4-uTime*.008,y*15.+4.)); c=mix(c,vec3(.36,.30,.60),smoothstep(.54,.72,cl)*.6*smoothstep(.0,.06,y)); float hl=.040+.028*sin(s.x*4.+2.)+.010*sin(s.x*11.); c=mix(c,vec3(.25,.19,.47),A(y-hl)); hl=.014+.016*sin(s.x*6.+.4)+.005*sin(s.x*23.); c=mix(c,vec3(.33,.22,.55),A(y-hl));
  } else if(uScene==8){ // nevada con pinos y luces
    c=mix(vec3(.90,.80,.88),vec3(.45,.55,.80),smoothstep(-.02,.34,y)); float hl=.055+.030*abs(sin(s.x*6.+1.))+.012*vn(vec2(s.x*40.,1.)); c=mix(c,mix(vec3(.70,.74,.90),vec3(.90,.92,.98),smoothstep(-.030,.0,y-hl)),A(y-hl));
    for(int i=0;i<3;i++){ float fi=float(i), per=.115+.055*fi, x=s.x+.041*fi+.02, k=floor(x/per), z=h21(vec2(k,fi+4.)), sc=.10+.045*fi+.04*z; vec2 q=vec2((fract(x/per)-.5)*per-(z-.5)*per*.35,y+.012)/sc; float d=9.; vec3 gr=mix(vec3(.56,.64,.80),vec3(.16,.34,.40),(fi+1.)/3.), wh=mix(vec3(.84,.87,.95),vec3(.92,.94,.98),fi*.5); c=mix(c,gr*.75,A(max(abs(q.x)-.05,abs(q.y-.08)-.12)*sc));
      for(int j=0;j<4;j++){ float y0=.18+.26*float(j), wd=.40-.085*float(j); vec2 t=q-vec2(0,y0); float e=max((abs(t.x)-wd*(1.-t.y/.42))*.72,-t.y-.02*sin(q.x*40.)); d=min(d,e); c=mix(c,gr*(.86+.05*float(j)),A(e*sc)); c=mix(c,wh,A(max(e,.030+.018*sin(q.x*34.+float(j)*2.)-(t.y-(.20-.55*abs(t.x))))*sc)); }
      if(i==2){ vec2 g=vec2(q.x*9.+.5*mod(floor(q.y*8.),2.),q.y*8.); vec2 id=floor(g); float h=h21(id+k); vec3 lc=h<.33?vec3(1.,.42,.50):h<.66?vec3(1.,.82,.40):vec3(.62,.60,1.); float tw=.6+.4*sin(uTime*2.+h*40.); float l=length(fract(g)-.5); c=mix(c,mix(lc,vec3(1.),.35*tw),smoothstep(.20,.13,l)*A((d+.04)*sc)); c+=lc*.16*tw*exp(-l*5.)*A(d*sc); } }
    for(int i=0;i<5;i++){ float fi=float(i), z=34.-5.*fi; vec2 q=s*z+vec2(sin(uTime*.5+fi)*.4+uTime*.10,uTime*(.55+.14*fi)); vec2 k=floor(q); float h=h21(k+fi*11.); vec2 f=fract(q)-.5-(vec2(h,h21(k+3.))-.5)*.6; c=mix(c,vec3(.97,.98,1.),step(.40,h)*smoothstep(.13,.06,length(f))*.9); }
  } else {
    float n=fbm(s*vec2(1.6,2.6)+vec2(uTime*.010,0)), m=fbm(s*3.4+n*2.); c=vec3(.012,.014,.045)+vec3(.30,.10,.62)*pow(n,2.4)*1.5+vec3(.05,.45,.62)*pow(m,3.6)*1.9;
    c+=(stars(s*60.,.95)+stars(s*130.+9.,.965)*.7)*vec3(.9,.95,1.);
    vec2 q=s-vec2(.62,.34); float r=length(q); float pl=smoothstep(.152,.148,r); float l=clamp(dot(vec3(q/.15,sqrt(max(0.,1.-r*r/.0225))),normalize(vec3(-.7,.5,.5))),0.,1.);
    c=mix(c,mix(vec3(.95,.55,.35),vec3(.70,.25,.45),fbm(vec2(q.x*3.,q.y*26.)))*(l+.03),pl); float rg=length(q*mat2(.94,.34,-.34,.94)*vec2(1.,4.2)); c+=vec3(.9,.7,.6)*.35*smoothstep(.03,.0,abs(rg-.25)-.02)*(1.-pl*step(0.,dot(q,vec2(-.34,.94))));
  }
  o=vec4(c,1);
}
"""
VS_FLOOR = "layout(location=0) in vec3 aP; uniform mat4 uVP; out vec3 vW; void main(){ vW=aP; gl_Position=uVP*vec4(aP,1); }"
FS_FLOOR = NOISE + SHADOW_FN + """
in vec3 vW; out vec4 o; uniform vec3 uEye,uAcc,uFoot; uniform float uTime,uBeat,uSoft; uniform int uScene;
float ln(float x,float w){ float d=abs(fract(x-.5)-.5),f=fwidth(x); return (1.-smoothstep(w,w+f*1.5,d))*clamp(.5/max(f,.001)*.25,0.,1.); }
void main(){
  float r=length(vW.xz), s=shadow(vW,1.), v=1.-abs(normalize(uEye-vW).y); vec3 c; float a;
  if(uScene==3){ discard; }
  if(uScene==9){ o=vec4(vec3(.02,.01,.03),(1.-s)*.38*smoothstep(2.2,.6,r)); return; }
  float disc=smoothstep(1.302,1.295,r), rim=smoothstep(.016,.004,abs(r-1.29));
  if(uScene==0){ float g=max(ln(vW.x*1.6,.012),ln(vW.z*1.6+uTime*.12,.012)); c=vec3(.028,.014,.07)+vec3(.95,.15,.85)*g*.70*exp(-r*.16); a=mix(.94,.62,disc);
    c=mix(c,vec3(.05,.03,.12),disc*.8); c+=uAcc*rim*(1.5+uBeat); c+=uAcc*.22*disc*ln(r*5.-uTime*.4,.02)*(1.-r*.5);
    c=mix(c,vec3(.24,.04,.20),smoothstep(5.,22.,r)); }
  else if(uScene==1){ c=mix(vec3(.84,.93,.90),vec3(.58,.79,.74),smoothstep(1.,16.,r)); c=mix(c,vec3(.93,.90,.94),disc); c=mix(c,uAcc,rim*.7); a=mix(1.,.86,disc); }
  else if(uScene>3){ vec2 e=normalize(uEye.xz+1e-4); float q=-dot(vW.xz,e), l=dot(vW.xz,vec2(-e.y,e.x)); a=1.; // q: distancia por detrás del personaje
    if(uScene==4){ float k=vW.x*3.2, b=floor(k); c=mix(vec3(.80,.60,.50),vec3(.70,.49,.42),h21(vec2(b,floor(vW.z*.55+h21(vec2(b,2.))*3.)))); c*=.94+.10*vn(vec2(vW.x*46.,vW.z*3.)); c=mix(c,c*.62,ln(k,.02)*.7); float rg=length(vW.xz); c=mix(c,vec3(.90,.72,.88),smoothstep(1.255,1.245,rg)); c=mix(c,vec3(.97,.92,.97),smoothstep(.03,.022,abs(rg-1.13))); c=mix(c,vec3(.93,.90,.95),smoothstep(2.12,2.13,q)); a=.93; if(q>2.25) discard; }
    else if(uScene==5){ c=mix(vec3(.56,.76,.50),vec3(.70,.84,.62),fbm(vW.xz*3.)); c*=.92+.12*vn(vW.xz*42.); float h=vn(vW.xz*17.)*.6+vn(vW.xz*31.+4.)*.4; c=mix(c,vec3(.96,.70,.81),smoothstep(.56,.62,h)*smoothstep(12.,2.,r)); c=mix(c,vec3(.93,.74,.84),smoothstep(2.,16.,r)*.75); }
    else if(uScene==6){ float sh=1.75+.10*sin(l*1.7+uTime*.5)+.16*sin(uTime*.6)+.05*sin(l*5.); vec3 sand=mix(vec3(.93,.76,.60),vec3(.88,.68,.55),fbm(vW.xz*5.))*(.95+.07*vn(vW.xz*60.)); sand=mix(sand,sand*.74,smoothstep(sh-.35,sh,q)); vec3 sea=mix(vec3(.42,.52,.68),vec3(.80,.48,.52),smoothstep(2.,20.,q)); float wv=vn(vec2(l*1.4,q*5.-uTime*.8)); sea+=vec3(1.,.72,.45)*smoothstep(.66,.80,wv)*(.18+.6*exp(-abs(l/(q+4.)-.125)*22.)); c=mix(sand,sea,smoothstep(sh,sh+.03,q)); c=mix(c,vec3(.97,.93,.92),smoothstep(.07,.03,abs(q-sh-.03-.04*vn(vec2(l*9.,uTime*.4))))); a=mix(1.,.86,smoothstep(sh-.3,sh,q)); }
    else if(uScene==7){ c=mix(vec3(.30,.20,.50),vec3(.40,.27,.62),fbm(vW.xz*3.)); float h=vn(vW.xz*24.)*.55+vn(vW.xz*53.)*.45; c=mix(c,vec3(.66,.48,.92),smoothstep(.54,.66,h)); c=mix(c,vec3(.17,.20,.30),smoothstep(.40,.30,h)*.7); c*=1.05-.25*smoothstep(1.,9.,r); }
    else { c=mix(vec3(.90,.92,.97),vec3(.80,.85,.95),fbm(vW.xz*1.8)); c-=.035*vn(vW.xz*30.); c=mix(c,vec3(.88,.86,.94),smoothstep(3.,16.,r)); } }
  else { c=vec3(.03,.035,.09)+uAcc*.10*ln(r*6.,.03); c+=uAcc*rim*1.8; float hx=ln(atan(vW.x,vW.z)*24./6.2832,.03)*step(.95,r); c+=uAcc*hx*.4*disc; a=.70*disc; }
  s=mix(s,1.,uSoft*.85); c*=mix(uScene==1||uScene>3?.62:.30,1.,s);
  o=vec4(c,a);
}
"""
VS_PART = """layout(location=0) in vec4 aP; layout(location=1) in vec4 aC; uniform mat4 uVP; uniform float uH; out vec4 vC;
void main(){ vC=aC; gl_Position=uVP*vec4(aP.xyz,1); gl_PointSize=clamp(aP.w*uH/gl_Position.w,1.,1024.); }"""
FS_PART = """in vec4 vC; out vec4 o; void main(){ vec2 q=gl_PointCoord*2.-1.; q.y=-q.y; float r=length(q); if(r>1.) discard;
 if(vC.a>4.){ // corazón, estrella, humo y vena de enfado: formas sólidas; lo que pasa del múltiplo de 2 es la opacidad
  float k=floor(vC.a/2.), a=vC.a-k*2., d, c_=0.; vec2 p=q;
  if(k<2.5){ p.y-=sqrt(abs(p.x))*.50-.12; d=length(p*vec2(1.05,1.25))-.80; }
  else if(k<3.5){ float t=atan(p.x,p.y),s=1.25664; t=abs(mod(t+s*.5,s)-s*.5); vec2 v=length(p)*vec2(cos(t),sin(t)),i=.40*vec2(cos(s*.5),sin(s*.5))-vec2(.92,0); d=dot(v-vec2(.92,0),normalize(vec2(i.y,-i.x))); }
  else if(k<4.5){ d=length(p)-.95; a*=smoothstep(1.,.1,r)*.8; }
  else if(k>5.5){ p=abs(p); d=length(p-vec2(.36))-.35; c_=1.; }
  else { p=abs(p); d=abs(length(p-vec2(.85))-.58)-.10; d=max(d,max(p.x,p.y)-.80); }
  float w=fwidth(d)*1.2, m=smoothstep(w,-w,d)*a; vec3 c=vC.rgb; if(k<3.5||c_>.5) c=mix(c,vec3(1.),.6*smoothstep(.34,.0,length(q-vec2(-.30,.34)))); o=vec4(c*m,m); return; }

 float ring=vC.a<0.?smoothstep(.12,.0,abs(r-.85)):pow(1.-r,2.2)+smoothstep(.34,.10,r)*1.2; o=vec4(vC.rgb*ring*abs(vC.a),0); }"""
FS_DOWN = """in vec2 uv; out vec4 o; uniform sampler2D uT; uniform vec2 uD; uniform float uCut;
void main(){ vec3 s=vec3(0); float w=0.; for(int i=-5;i<=5;i++){ float g=exp(-float(i*i)/11.); vec3 c=texture(uT,uv+uD*float(i)).rgb; if(!(dot(c,c)<1e9)) c=vec3(0);
  if(uCut>0.) c=max(c-uCut,0.)/(1.+max(c-uCut,0.)*.35); s+=min(c,vec3(6))*g; w+=g; } o=vec4(s/w,1); }"""
FS_POST = NOISE + """in vec2 uv; out vec4 o; uniform sampler2D uT,uG; uniform float uBloom,uPlain,uFlash,uSan,uPsy,uTime,uKick;
void main(){ vec2 p=uv,q=uv-.5; float tk=floor(uTime*9.);
  if(uPsy>0.){ // los bloques cambian de sitio pero no de brillo: sin parpadeos de pantalla completa
    float row=floor(uv.y*mix(14.,46.,h21(vec2(tk,1.)))), n=h21(vec2(row,tk)); p.x+=step(1.-.20*uPsy*uPsy,n)*(h21(vec2(row,tk+5.))-.5)*.16*uPsy;
    vec2 bl=floor(uv*vec2(11.,7.)); p+=step(1.-.07*uPsy*uPsy,h21(bl+tk*1.7))*(vec2(h21(bl+tk),h21(bl-tk))-.5)*.12*uPsy;
    p.x+=sin(uv.y*7.+uTime*2.3)*.006*uPsy; p.y+=sin(uv.x*5.+uTime*1.7)*.004*uPsy; }
  p=.5+(p-.5)*(1.-.05*uKick); float ab=.0035*uSan+.011*uPsy*(.55+.45*sin(uTime*3.1))+.018*uKick; vec2 d=q*ab*2.+vec2(ab*.45,0);
  vec3 c=vec3(texture(uT,p+d).r,texture(uT,p).g,texture(uT,p-d).b);
  if(uKick+uSan>.01){ vec3 r=vec3(0); for(int i=1;i<=7;i++) r+=texture(uT,.5+(p-.5)*(1.-float(i)*(.009*uSan+.030*uKick))).rgb; float m=smoothstep(.22,.75,length(q))*min(1.,uSan*.9+uKick); c=mix(c,r/7.,m); }
  if(uPlain<.5){ c+=texture(uG,p).rgb*uBloom*(1.+.5*uPsy+.25*uSan); c*=1.-dot(q,q)*(.42+.9*uPsy+.5*uSan); }
  float l=dot(c,vec3(.3,.59,.11));
  if(uPlain<.5) c=mix(c,mix(vec3(.00,.055,.05),vec3(.78,1.10,.92),clamp(l*1.15,0.,1.5))*.55+c*vec3(.55,.80,.72),uSan*.62);
  c=mix(c,vec3(l*1.45+.035,l*.24,l*.26)*.6+c*vec3(.62,.16,.20),uPsy*(uPlain<.5?.80:.0));
  if(uPlain<.5){ float pulse=pow(.5+.5*sin(uTime*5.),3.); c+=vec3(.42,.0,.03)*dot(q,q)*uPsy*(.7+.6*pulse); c*=1.-.16*uPsy*step(.5,fract(gl_FragCoord.y/4.)); c+=(h21(uv*913.+fract(uTime))-.5)*(.02+.10*uPsy);
    c+=uFlash*.10; c=max(c,0.); vec3 k=min(c,1.); c=mix(c,max(c-1.,0.)+k*k*(3.-2.*k),.12); vec3 x=max(c-.80,0.); c=min(c,.80)+x/(1.+x*2.6)*.52; }
  o=vec4(c,1); }"""
VS_RECT = "uniform vec4 uR; out vec2 uv; void main(){ vec2 q=vec2(gl_VertexID&1,gl_VertexID>>1); uv=vec2(q.x,1.-q.y); gl_Position=vec4(mix(uR.xy,uR.zw,q),0,1); }"
FS_RECT = "in vec2 uv; out vec4 o; uniform sampler2D uT; uniform float uA; void main(){ o=texture(uT,uv); o.a*=uA; }"


VS_SH = "layout(location=0) in vec3 aP; uniform mat4 uVP,uM; uniform vec4 uC4; out vec3 vL; void main(){ vL=aP; gl_Position=uVP*vec4((uM*vec4(aP*uC4.w,1)).xyz+uC4.xyz,1); }"
FS_SH = """in vec3 vL; out vec4 o; uniform vec3 uCol; uniform float uT,uA,uK;
float hex(vec2 p){ p=abs(p); return max(dot(p,vec2(.5,.8660254)),p.x); }
void main(){ vec2 p=vL.xy*7.5, s=vec2(1.,1.7320508), a=mod(p,s)-s*.5, b=mod(p-s*.5,s)-s*.5, g=dot(a,a)<dot(b,b)?a:b, id=p-g; float e=.5-hex(g);
 float r=length(vL.xy), grow=smoothstep(uA*1.35,uA*1.35-.25,r), edge=smoothstep(.055,.0,e), w=pow(max(0.,sin(r*9.-uT*5.)),6.);
 float cell=.5+.5*sin(uT*2.+id.x*3.1+id.y*5.3), rim=smoothstep(.86,.985,r)*smoothstep(1.,.99,r);
 o=vec4(uCol*(edge*(.45+.8*w)+.03+.08*cell*cell+rim*.9)*grow*uA*uK,0.); }"""


def perspective(fov, asp, n, f, sx=0.):
    t = 1 / math.tan(math.radians(fov) / 2)
    return np.array([[t / asp, 0, -sx, 0], [0, t, 0, 0], [0, 0, (f + n) / (n - f), 2 * f * n / (n - f)], [0, 0, -1, 0]])


def look(eye, to):
    z = eye - to
    z = z / np.linalg.norm(z)
    x = np.cross((0, 1, 0), z)
    x /= np.linalg.norm(x)
    m = np.eye(4)
    m[:3, :3] = [x, np.cross(z, x), z]
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def norm(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


LIGHTS = [  # sol, color, cielo, suelo
    (norm((.45, .85, .75)), (1.0, .93, .98), (.42, .36, .72), (.42, .12, .36)),
    (norm((.50, 1.0, .70)), (1.0, .97, .90), (.62, .74, .92), (.55, .50, .50)),
    (norm((-.55, .80, .75)), (.98, .95, 1.0), (.30, .36, .62), (.12, .20, .34)),
    (norm((.35, .85, .85)), (1.0, .98, .96), (.55, .56, .62), (.42, .42, .46)),
    (norm((.40, .90, .80)), (1.0, .95, .90), (.62, .60, .76), (.52, .44, .48)),
    (norm((.50, 1.0, .70)), (1.0, .97, .93), (.66, .70, .86), (.56, .50, .52)),
    (norm((.65, .60, .55)), (1.0, .88, .76), (.66, .56, .72), (.58, .42, .42)),
    (norm((.55, .90, .60)), (.86, .88, 1.0), (.46, .45, .74), (.30, .24, .48)),
    (norm((.40, 1.0, .70)), (.96, .97, 1.0), (.66, .72, .88), (.62, .64, .74)),
    (norm((.40, .90, .80)), (1.0, .95, .90), (.62, .60, .76), (.52, .44, .48)),  # mi cuarto: se recalcula con la foto
]
SCENES = ("Neón", "Pastel", "Cosmos", "Croma", "Cuarto", "Sakura", "Playa", "Noche", "Nieve", "Mi cuarto")
MAXP = 2200
FS_GHOST = "in vec3 vW,vN,vL,vLN; out vec4 o; uniform vec3 uC,uEye; uniform float uA; void main(){ float f=1.-abs(dot(normalize(vN),normalize(uEye-vW))); o=vec4(uC*(.55+1.1*f*f),uA*(.62+.38*f)); }" 


EYES = ("sona", "girl", "boy")  # tipos de ojos dibujados; el orden es el de uEyeT


def eye_type(face):
    """Número del tipo de ojos de un personaje, o -1 si usa los pintados de siempre."""
    e = face.get("eyes") or ("sona" if face["style"] == 6 else None)
    return EYES.index(e) if e else -1


def load_art(kind="sona"):
    """Dibujo de los ojos como textura: uno de EYES o la ruta de otro dibujo con las mismas capas."""
    raw = np.fromfile(Path(__file__).resolve().parent / "arte" / f"{kind}.png" if kind in EYES else kind, np.uint8)
    im = cv2.cvtColor(cv2.imdecode(raw, cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA)
    t = Texture(im.shape[1], im.shape[0])
    t.upload(im)
    return t.mipmap()


class Renderer:
    def __init__(self):
        gl.load()
        self.p_body, self.p_line = Program(VS_BODY, FS_BODY, "cuerpo"), Program(VS_LINE, FS_LINE, "línea")
        self.p_depth = Program(VS_DEPTH, "void main(){}", "sombra")
        self.p_bg, self.p_floor = Program(VS_QUAD, FS_BG, "fondo"), Program(VS_FLOOR, FS_FLOOR, "suelo")
        self.soft = 0.  # 0 luz normal, 1 luz suave casi sin sombras
        self.p_part = Program(VS_PART, FS_PART, "partículas")
        self.p_down, self.p_post = Program(VS_QUAD, FS_DOWN, "bloom"), Program(VS_QUAD, FS_POST, "final")
        self.p_ghost = Program(VS_BODY, FS_GHOST, "estela")
        self.p_shield = Program(VS_SH, FS_SH, "escudo")
        n, m = 14, 41  # casquete curvo
        rr, th = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 2 * np.pi, m), indexing="ij")
        dome = np.stack([rr * np.cos(th), rr * np.sin(th), np.sqrt(1.7 - rr * rr) - .55], -1).reshape(-1, 3)
        q = [(i * m + j, i * m + j + 1, (i + 1) * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(n - 1) for j in range(m - 1)]
        self.dome = Mesh(dome, [3], np.array(q))
        self.p_rect = Program(VS_RECT, FS_RECT, "panel")
        self.empty = gl.gen("VertexArrays")
        R = 40.
        self.floor = Mesh(np.array([[-R, 0, -R], [-R, 0, R], [R, 0, -R], [R, 0, R]]), [3])
        self.pmesh = Mesh(np.zeros((MAXP, 8), np.float32), [4, 4], dynamic=True)
        self.sh_fbo = gl.gen("Framebuffers")
        self.art, self.own = {k: load_art(k) for k in EYES}, None
        self.sh_tex = Texture(2048, 2048, 0x81A6, 0x1902, 0x1405)
        gl.glTexParameteri(0x0DE1, 0x884C, 0x884E)
        gl.glTexParameteri(0x0DE1, 0x884D, 0x0203)
        gl.glBindFramebuffer(0x8D40, self.sh_fbo)
        gl.glFramebufferTexture2D(0x8D40, 0x8D00, 0x0DE1, self.sh_tex.id, 0)
        gl.glDrawBuffer(0)
        gl.glReadBuffer(0)
        self.targets, self.size, self.parts, self.every, self.scene = [], None, [], [], 0
        self.lvp = np.eye(4)
        self.prenda = None  # cómo va la prenda que se está quitando o poniendo
        self.photo, self.prop = None, None  # foto de fondo; función que dibuja lo que lleva en la mano

    def show(self, tag):
        """Elige las piezas visibles (ropa joven o adulta) y rehace la malla única de sombras y siluetas."""
        if tag == self.tag:
            return
        self.tag = tag
        self.parts = [x for x in self.every if x[1].get("only") in (None, tag)]
        if getattr(self, "whole", None):
            self.whole.free()
        off, idx, data = 0, [], []
        for p in self.src:
            if p["mat"].get("only") in (None, tag) and not p["mat"].get("alpha") and not p["mat"].get("prenda") and not p["mat"].get("suelto"):
                idx.append(p["index"] + off)
                data.append(p["data"])
                off += len(p["data"])
        self.whole = Mesh(np.concatenate(data), [3, 3, 4, 4], np.concatenate(idx))

    def cambia_pieza(self, p):
        """Vuelve a subir la malla de una sola pieza, mientras se esculpe."""
        for k, (m, mat) in enumerate(self.every):
            if mat is p["mat"]:
                m.free()
                self.every[k] = Mesh(p["data"], [3, 3, 4, 4], p["index"]), mat
                self.parts = [x for x in self.every if x[1].get("only") in (None, self.tag)]

    def set_avatar(self, a):
        for m, _ in self.every:
            m.free()
        self.parts = self.every = [(Mesh(p["data"], [3, 3, 4, 4], p["index"]), p["mat"]) for p in a["parts"]]
        self.src, self.tag = a["parts"], None
        self.own = load_art(a["arte"]) if a.get("arte") else None
        self.show("joven")
        self.face, self.acc0 = a["face"], tuple(int(a["accent"][i:i + 2], 16) / 255 for i in (0, 2, 4))
        self.acc = self.acc0

    def resize(self, w, h):
        if self.size == (w, h):
            return
        for t in self.targets:
            t.free()
        self.size = (w, h)
        self.ms, self.hdr = Target(w, h, 4), Target(w, h)
        self.b1, self.b2 = Target(w // 6, h // 6), Target(w // 6, h // 6)
        self.out = Target(w, h, 0, 0x8058)
        self.targets = [self.ms, self.hdr, self.b1, self.b2, self.out]

    def tri(self):
        gl.glBindVertexArray(self.empty)
        gl.glDrawArrays(4, 0, 3)

    def draw(self, pal, face, eye, to, fov, shift, t, root, points=None, beat=0., flash=0.,
             ghosts=(), san=0., psy=0., kick=0., wall=0., big=1., shield=None, clones=()):
        """ghosts: lista de (paleta, color, alfa). t es el tiempo del mundo; wall, el real."""
        w, h = self.size
        self.acc = tuple(np.array(self.acc0) * (1 - psy) + np.array((1., .07, .10)) * psy)
        sun, sunc, sky, gnd = LIGHTS[self.scene]
        # --- mapa de sombras
        c = np.array([root[0], .9 * big, root[2]])
        lv = look(c + sun * 4, c)
        lp = np.diag([1 / (1.5 * big), 1 / (1.5 * big), -2 / 7.5, 1.])
        lp[2, 3] = -8.5 / 7.5
        self.lvp = lp @ lv
        gl.glEnable(0x0B71)
        gl.glDisable(0x0BE2)
        gl.glDepthMask(1)
        gl.glEnable(0x0B44)
        gl.glCullFace(0x0405)
        gl.glBindFramebuffer(0x8D40, self.sh_fbo)
        gl.glViewport(0, 0, 2048, 2048)
        gl.glClear(0x100)
        for b in (pal, *clones):
            self.p_depth.use(uB=b, uVP=self.lvp)
            self.whole.draw()
        # --- escena
        self.ms.bind()
        gl.glClear(0x4100)
        proj = perspective(fov, w / h, .05, 90, shift)
        vp = self.vp = proj @ look(eye, to)
        gl.glDepthMask(0)
        fit, pan = (1., 1.), (0., 0.)
        if self.scene == 9 and self.photo:
            self.photo.bind(2)
            k = (w / h) / (self.photo.w / self.photo.h)
            fit, pan = (1., 1 / k) if k > 1 else (k, 1.), (float(np.clip((eye[0] - to[0]) * .006, -.018, .018)), 0.)
        self.p_bg.use(uIVP=np.linalg.inv(vp), uEye=eye, uAcc=self.acc, uTime=t, uBeat=beat, uScene=self.scene, uPhoto=2, uFit=fit, uPan=pan)
        self.tri()
        gl.glDepthMask(1)
        (self.own or self.art[EYES[max(0, eye_type(self.face))]]).bind(1)
        self.sh_tex.bind(0)
        common = dict(uB=pal, uVP=vp, uLVP=self.lvp, uSoft=self.soft, uSh=0, uArt=1, uEyeT=eye_type(self.face), uEye=eye, uSun=sun, uSunC=sunc, uSky=sky, uGnd=gnd,
                      uAcc=self.acc, uTime=t, uBeat=beat, uPsy=float(psy), uF=np.asarray(face, np.float32), uIris=self.face["iris"],
                      uIris2=self.face["iris2"], uBrow=self.face["brow"], uEP=self.face["eye"], uES=self.face["size"],
                      uEk=self.face.get("ek", (1., 1.)), uTr=self.face.get("tr", (0., 0., 0., 1.)))
        if self.scene != 3 and eye[1] > .02:
            gl.glCullFace(0x0404)  # el reflejo invierte el orden de los triángulos
            if self.scene != 9:
                self.p_body.use(uFlip=1., **common)
                self._parts(self.p_body)
            gl.glEnable(0x0BE2)
            gl.glBlendFunc(0x0302, 0x0303)
            gl.glDisable(0x0B44)
            gl.glDisable(0x0B71)
            self.p_floor.use(uSoft=self.soft, uVP=vp, uLVP=self.lvp, uSh=0, uEye=eye, uAcc=self.acc, uTime=t, uBeat=beat, uScene=self.scene)
            self.floor.draw(5)
            gl.glEnable(0x0B71)
            gl.glDisable(0x0BE2)
            gl.glEnable(0x0B44)
            gl.glClear(0x100)
        gl.glCullFace(0x0405)
        if ghosts:  # primero solo profundidad y luego color, para que cada copia sea una silueta limpia
            gl.glEnable(0x0BE2)
            gl.glBlendFunc(0x0302, 0x0303)
            for gp, col, al in ghosts:
                gl.glClear(0x100)
                gl.glColorMask(0, 0, 0, 0)
                self.p_ghost.use(uB=gp, uVP=vp, uFlip=0., uEye=eye, uC=col, uA=float(al))
                self.whole.draw()
                gl.glColorMask(1, 1, 1, 1)
                gl.glDepthFunc(0x0203)
                self.whole.draw()
                gl.glDepthFunc(0x0201)
            gl.glDisable(0x0BE2)
            gl.glClear(0x100)
        for b in clones:
            self.p_body.use(uFlip=0., **{**common, "uB": b})
            self._parts(self.p_body)
            self._parts(self.p_body, True)
        self.p_body.use(uFlip=0., **common)
        self._parts(self.p_body)
        gl.glCullFace(0x0404)
        self.p_line.use(uB=pal, uVP=vp, uRes=(w, h))
        for m, mat in self.parts:
            if mat["line"] and self.ropa(self.p_line, mat):
                k = np.array(mat["color"])
                self.p_line.set(uLine=mat["line"], uCol=tuple(k * k * .16 + (.030, .018, .060)))
                m.draw()
        gl.glCullFace(0x0405)
        if self.prop:
            self.prop(vp, eye, LIGHTS[self.scene])
        if any(k.get("alpha") for _, k in self.parts):
            self.p_body.use(uFlip=0., **common)
            self._parts(self.p_body, True)
        if shield and shield[2] > .01:
            c, Rm, a, col = shield
            M = np.eye(4)
            M[:3, :3] = Rm
            gl.glEnable(0x0BE2)
            gl.glBlendFunc(1, 1)
            gl.glDepthMask(0)
            gl.glDisable(0x0B44)
            self.p_shield.use(uVP=vp, uM=M, uC4=(*c, .62 * big), uCol=col, uT=float(wall % 600), uA=float(a), uK=.45 if self.scene == 1 else .85)
            self.dome.draw()
            gl.glEnable(0x0B44)
            gl.glDepthMask(1)
            gl.glDisable(0x0BE2)
        if points is not None and len(points):
            n = min(MAXP, len(points))
            self.pmesh.update(points[:n])
            gl.glEnable(0x8642)
            gl.glEnable(0x0BE2)
            gl.glBlendFunc(1, 0x0303)
            gl.glDepthMask(0)
            self.p_part.use(uVP=vp, uH=h / math.tan(math.radians(fov) / 2))
            self.pmesh.draw(0, n)
            gl.glDepthMask(1)
        # --- bloom y composición
        gl.glDisable(0x0BE2)
        gl.glDisable(0x0B71)
        gl.glDisable(0x0B44)
        self.ms.resolve(self.hdr)
        plain = self.scene == 3
        if not plain:
            for dst, src, d, cut in ((self.b1, self.hdr, (2.6 / w, 0), .92), (self.b2, self.b1, (0, 6. / h), 0.),
                                     (self.b1, self.b2, (9. / w, 0), 0.), (self.b2, self.b1, (0, 9. / h), 0.)):
                dst.bind()
                src.tex.bind(0)
                self.p_down.use(uT=0, uD=d, uCut=cut)
                self.tri()
        self.out.bind()
        self.b2.tex.bind(1)
        self.hdr.tex.bind(0)
        self.p_post.use(uT=0, uG=1, uBloom=.85, uPlain=float(plain), uFlash=float(flash), uSan=float(san), uPsy=float(psy), uKick=float(kick), uTime=float(wall % 600))
        self.tri()

    def ropa(self, p, k):
        """Coloca la prenda si se está cambiando. False: ahora mismo no se ve."""
        d, x = self.prenda, k.get("prenda")
        if x is None:
            p.set(uPrenda=(0., 0., 1., 0.))
            return True
        if d is None or x == "espera" or (x == "vieja") != d["quita"] or d["forma"][2] < .02:
            return False
        p.set(uPrenda=d["forma"], uCentro=d["centro"], uEje=d["eje"], uAncho=float(d["ensancha"]))
        return True

    def _parts(self, p, clear=False):
        """clear=False dibuja las piezas opacas; clear=True, las transparentes."""
        if clear:
            gl.glEnable(0x0BE2)
            gl.glBlendFunc(0x0302, 0x0303)
        for m, k in self.parts:
            if bool(k.get("alpha")) != clear or not self.ropa(p, k):
                continue
            p.set(uAl=float(k.get("alpha", 1.)))
            p.set(uCol=k["color"], uCol2=k["color2"], uGrad=k["grad"], uDeco=k["deco"], uFace=k["face"], uGloss=k["gloss"], uGlow=float(k["glow"]))
            m.draw()
        p.set(uPrenda=(0., 0., 1., 0.))
        if clear:
            gl.glDisable(0x0BE2)

    def grab(self):
        w, h = self.size
        gl.glBindFramebuffer(0x8D40, self.out.fbo)
        buf = np.empty((h, w, 4), np.uint8)
        gl.glPixelStorei(0x0D05, 1)
        gl.glReadPixels(0, 0, w, h, 0x80E1, 0x1401, gl.ptr(buf))
        return buf[::-1, :, :3]

    def present(self):
        w, h = self.size
        gl.glBindFramebuffer(0x8CA8, self.out.fbo)
        gl.glBindFramebuffer(0x8CA9, 0)
        gl.glBlitFramebuffer(0, 0, w, h, 0, 0, w, h, 0x4000, 0x2600)
        gl.glBindFramebuffer(0x8D40, 0)
        gl.glViewport(0, 0, w, h)

    def rect(self, tex, x, y, w, h, alpha=1.):
        W, H = self.size
        gl.glEnable(0x0BE2)
        gl.glBlendFunc(0x0302, 0x0303)
        tex.bind(0)
        self.p_rect.use(uT=0, uA=float(alpha), uR=(x / W * 2 - 1, 1 - (y + h) / H * 2, (x + w) / W * 2 - 1, 1 - y / H * 2))
        gl.glBindVertexArray(self.empty)
        gl.glDrawArrays(5, 0, 4)
        gl.glDisable(0x0BE2)
