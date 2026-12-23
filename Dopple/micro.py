"""Zoom hasta los átomos: lo que se ve al acercarse a una pieza más de lo que da su malla. Es una recreación, no una simulación."""
import math

import catalogo as cat

ETAPAS = 6
# (símbolo, nombre, protones, neutrones, color del átomo)
C, O_, SI, FE = ("C", "carbono", 6, 6, "#4a4d55"), ("O", "oxígeno", 8, 8, "#e0453a"), ("Si", "silicio", 14, 14, "#c9a66b"), ("Fe", "hierro", 26, 30, "#c0693f")
METALES = {"Oro": ("Au", "oro", 79, 118, "#ffc24a"), "Plata": ("Ag", "plata", 47, 60, "#dfe3ea"), "Cobre": ("Cu", "cobre", 29, 34, "#e58a5c")}
DE_TEXTURA = {**{t: C for t in ("Madera", "Tablas", "Hierba", "Tela", "Cuero", "Pelo", "Chocolate", "Camuflaje", "Rayas", "Lunares", "Cuadros")},
              **{t: O_ for t in ("Agua", "Hielo", "Nieve")}, **{t: SI for t in ("Ladrillo", "Piedra", "Empedrado", "Mármol", "Tierra", "Arena", "Lava", "Baldosas", "Bloque")},
              **{t: FE for t in ("Metal cepillado", "Óxido")}}
VIVOS = ("Madera", "Tablas", "Hierba", "Cuero", "Pelo")
ANCHOS = (2e-4, 4e-8, 6e-10, 2.4e-14, 3e-15, 8e-19, 1e-22)   # metros que caben en la pantalla al empezar cada etapa


def de_que(o):
    """(elemento, si es un cristal metálico, si tiene células)"""
    if o["forma"] == "Personaje":
        return C, False, True
    if o["tex"] in DE_TEXTURA:
        e = DE_TEXTURA[o["tex"]]
        return e, e is FE, o["tex"] in VIVOS
    if o["metal"] > .5:
        for n, e in METALES.items():
            if cat.MATERIALES[n]["color"].lower() == o["color"].lower():
                return e, True, False
        return FE, True, False
    return (SI, False, False) if o["alfa"] < .9 else (C, False, False)


def medida(z):
    i = min(ETAPAS - 1, int(z))
    m = 10 ** (math.log10(ANCHOS[i]) + (z - i) * (math.log10(ANCHOS[i + 1]) - math.log10(ANCHOS[i])))
    for u, k in (("mm", 1e-3), ("µm", 1e-6), ("nm", 1e-9), ("pm", 1e-12), ("fm", 1e-15)):
        if m >= k:
            return f"{m / k:.3g} {u}".replace(".", ",")
    return f"{m / 1e-15:.1e} fm".replace(".", ",")


def rotulo(z, o):
    (s, n, p, q, _), metal, vivo = de_que(o)
    return (("Células" if vivo else "Superficie al microscopio"), (f"Red de átomos de {n}" if metal else f"Moléculas: átomos de {n} y sus vecinos"), f"Un átomo de {n} ({s}): electrones y, en el centro, el núcleo",
            f"Núcleo: {p} protones (rojos) y {q} neutrones (azules)", "Dentro de un protón: tres quarks unidos por gluones", "Más allá no se sabe qué hay. Sigue: aquí vuelve a empezar tu escena")[min(ETAPAS - 1, int(z))]


F_MICRO = """#version 330 core
in vec2 uv; out vec4 C; uniform vec2 uRes; uniform float uZ,uT; uniform vec3 uCol,uAtomo; uniform mat3 uR; uniform int uMetal,uVivo,uP,uN2;
const float K=14.;
float h1(vec3 p){ return fract(sin(dot(p,vec3(127.1,311.7,74.7)))*43758.5453); }
vec3 h3(float i){ return fract(sin(vec3(i,i+17.3,i+41.9)*vec3(12.9898,78.233,37.719))*43758.5453); }
float n2(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3-2*f);
  return mix(mix(h1(vec3(i,1)),h1(vec3(i+vec2(1,0),1)),f.x),mix(h1(vec3(i+vec2(0,1),1)),h1(vec3(i+1,1)),f.x),f.y); }
float fbm(vec2 p){ float s=0,a=.5; for(int i=0;i<7;i++){ s+=a*n2(p); p=mat2(1.6,1.2,-1.2,1.6)*p; a*=.5; } return s; }
vec3 bola(vec3 n,vec3 c){ // dibujo animado: dos tonos, brillo y borde
  float l=smoothstep(.05,.25,dot(n,normalize(vec3(-.45,.7,.6)))), b=smoothstep(.955,.97,dot(n,normalize(vec3(-.3,.5,.85))));
  return mix(c*vec3(.50,.42,.66),c,l)*mix(.35,1,smoothstep(.12,.34,n.z))+b*.7; }
vec3 e0(vec2 p){ // superficie, o células
  if(uVivo==1){ vec2 q=p*5+3, i=floor(q); float d1=9,d2=9; vec2 c=vec2(0); float id=0;
    for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ vec2 g=i+vec2(x,y); vec3 r=h3(g.x*7.1+g.y*113.7); vec2 o=g+.5+.34*sin(uT*.5+6.28*r.xy); float d=length(q-o);
      if(d<d1){ d2=d1; d1=d; c=q-o; id=r.z; } else d2=min(d2,d); }
    vec3 k=mix(uCol,vec3(1,.80,.76),.35)*(.80+.25*id)*(.86+.28*fbm(p*60)); k=mix(k*.38,k,smoothstep(.03,.12,d2-d1));
    float nu=length(c-vec2(.05)); k=mix(k,mix(vec3(.42,.16,.42),uCol,.25)*(.8+.4*fbm(c*22)),smoothstep(.20,.17,nu)); return k; }
  float e=.004; vec2 q=p*7; if(uMetal==1) q=vec2(p.x*1.6,p.y*26);
  float a=fbm(q),b=fbm(q+vec2(e*9,0)),c=fbm(q+vec2(0,e*9)); vec3 n=normalize(vec3(a-b,a-c,.045));
  return uCol*(.35+.85*max(0,dot(n,normalize(vec3(-.4,.6,.7)))))*(.75+.5*a)+pow(max(0,dot(n,normalize(vec3(-.3,.5,.85)))),30)*(uMetal==1?.5:.12);
}
float red(vec3 p,out float tipo){ // átomos y enlaces repetidos sin fin; el del origen es el protagonista
  vec3 i=floor(p+.5), q=p-i; tipo=uMetal==1?0:mod(i.x+i.y*2.+i.z,3.); float r=uMetal==1?.40:tipo<.5?.31:tipo<1.5?.20:.26;
  float d=length(q)-r; vec3 a=abs(q); float b=min(length(a.xy),min(length(a.yz),length(a.zx)))-.055; if(uMetal==0&&b<d){ d=b; tipo=5; } return d; }
vec3 e1(vec2 p){ vec3 f=normalize(vec3(-.25,-.35,-1))*uR; f=vec3(0,0,-1)*uR; vec3 o=(vec3(p*9,0))*uR, bg=mix(vec3(.02,.03,.08),uAtomo*.12,.5); float t=-.42,ti; vec3 c=bg;
  for(int i=0;i<8;i++){ if(red(o+f*t,ti)<.0) t+=.12; else break; }
  for(int i=0;i<70;i++){ float d=red(o+f*t,ti); if(d<.002){ vec3 q=o+f*t; vec2 e=vec2(.002,0); float z; vec3 n=normalize(vec3(red(q+e.xyy,z)-red(q-e.xyy,z),red(q+e.yxy,z)-red(q-e.yxy,z),red(q+e.yyx,z)-red(q-e.yyx,z)));
      vec3 k=ti>4?vec3(.55,.58,.66):ti<.5?uAtomo:ti<1.5?vec3(.93):vec3(.30,.48,.85); c=mix(bola(uR*n,k),bg,1-exp(-max(0,t)*.33)); break; } t+=d*.8; if(t>9) break; }
  return c; }
vec3 e2(vec2 p){ // el átomo: nubes de electrones por capas y el núcleo, diminuto
  float r=length(p); vec3 c=vec3(.012,.016,.05)+uAtomo*.05*exp(-r*2.); int q=uP,k=0; float cap[5]=float[](2.,8.,18.,32.,32.);
  for(int s=0;s<5&&q>0;s++){ float R=.07+.085*s, nube=exp(-pow((r-R)/.030,2.)); c+=mix(vec3(.15,.45,1),vec3(.6,.35,1),s/4.)*nube*(.10+.16*fbm(vec2(atan(p.y,p.x)*3.+uT*.3*(s+1),r*30)));
    int m=min(q,int(cap[s])); q-=m; int v=min(m,8); for(int i=0;i<v;i++){ float a=6.2832*i/v+uT*(1.5-.2*s); vec3 g=h3(float(s*11+i/2)); vec3 u=normalize(g-.5),w=normalize(cross(u,vec3(.3,.8,.5)));
      vec3 e=uR*(R*(u*cos(a)+w*sin(a))); float d=length(p-e.xy); c+=vec3(.55,.85,1)*(exp(-d*d*26000.)*1.3+exp(-d*90.)*.25)*(.65+.35*e.z/R); } }
  c+=vec3(1,.55,.3)*(exp(-r*r*60000.)*2.+exp(-r*110.)*.8); return c; }
vec3 e3(vec2 p){ // el núcleo: bolas empaquetadas
  int n=min(uP+uN2,90); float R=.040*pow(float(n),.3334)+.012, z=-9; vec3 c=vec3(.035,.012,.03)+vec3(.9,.35,.15)*.35*exp(-max(0,length(p)-R)*9.), k; vec3 nn;
  for(int i=0;i<n;i++){ vec3 q; if(i==0) q=vec3(0,0,R); else { float y=1-2*(i+.5)/n, a=i*2.39996; q=uR*(vec3(sqrt(1-y*y)*cos(a),y,sqrt(1-y*y)*sin(a))*R*(i%3==0?.55:1.)); }
    q+=.0035*sin(uT*9.+h3(float(i))*6.28)*(i==0?0.:1.); float d=length(p-q.xy), s=.047; if(d<s){ float zz=q.z+sqrt(s*s-d*d); if(zz>z){ z=zz; nn=vec3(p-q.xy,zz-q.z)/s; k=(i==0||h1(vec3(i,3,7))<float(uP)/float(uP+uN2))?vec3(.93,.27,.22):vec3(.36,.50,.80); } } }
  if(z>-9) c=bola(nn,k)*mix(.45,1,smoothstep(-R,R,z)); return c; }
float seg(vec2 p,vec2 a,vec2 b){ vec2 d=b-a; return length(p-a-d*clamp(dot(p-a,d)/dot(d,d),0,1)); }
vec3 e4(vec2 p,float f){ // dentro del protón: tres quarks y los gluones que los atan
  float r=length(p); vec3 c=vec3(.05,.01,.03)+vec3(.6,.10,.12)*smoothstep(.46,.0,r)*(.5+.6*fbm(p*9.+uT*.4))+vec3(1,.45,.4)*exp(-pow((r-.44)/.012,2.))*.5; vec2 q[3]; float x=1-smoothstep(.0,.55,f);
  for(int i=0;i<3;i++){ float a=2.0944*i+uT*.7; q[i]=vec2(cos(a),sin(a))*(.20+.03*sin(uT*2.3+i*2.))+.018*sin(uT*vec2(7.,8.3)+i*3.); } vec2 mv=q[0]*(1-x); 
  for(int i=0;i<3;i++) q[i]-=mv; vec2 m=(q[0]+q[1]+q[2])/3.;
  for(int i=0;i<3;i++){ float d=seg(p,q[i],m)+.010*sin(length(p-m)*110.-uT*14.); c+=vec3(1,.85,.45)*(exp(-d*d*9000.)*.8+exp(-d*45.)*.18); }
  vec3 k[3]=vec3[](vec3(1,.25,.22),vec3(.3,.95,.4),vec3(.35,.5,1)); for(int i=0;i<3;i++){ float d=length(p-q[i]); if(d<.052) c=bola(vec3(p-q[i],sqrt(.0027-d*d))/.052,k[i]); else c+=k[i]*exp(-(d-.052)*38.)*.4; }
  return c; }
vec3 e5(vec2 p,float f){ // el vacío... y una luz al fondo
  float r=length(p); vec3 c=vec3(.004,.004,.016); for(int l=0;l<3;l++){ vec2 q=p*(14.+9.*l), i=floor(q); vec3 h=h3(i.x*3.7+i.y*91.3+l*17.); float d=length(fract(q)-.2-.6*h.xy); c+=step(.6,h.z)*exp(-d*d*260.)*vec3(.7,.8,1)*(.5+.5*sin(uT*2.+h.x*20.)); }
  c+=vec3(.25,.35,.9)*.25*exp(-r*5.)*fbm(vec2(atan(p.y,p.x)*2.,log(r+.01)*3.-uT*.4)); float g=pow(max(0,f),2.); return c+vec3(.75,.88,1)*(exp(-r*r*mix(9000.,3.,g))*1.4+g*g*.9); }
vec3 etapa(int k,vec2 p,float f){ vec2 q=p*pow(K,-f); return k==0?e0(q):k==1?e1(q):k==2?e2(q):k==3?e3(q):k==4?e4(q,f):e5(p,f); }
void main(){
  vec2 p=(uv-.5)*vec2(uRes.x/uRes.y,1); float z=min(uZ,5.999); int k=int(z); float f=z-k; vec3 c=etapa(k,p,f); float x=smoothstep(.68,1,f);
  if(x>0&&k<5) c=mix(c,etapa(k+1,p,f-1),x);
  c=clamp(c,0,1); C=vec4(pow(c,vec3(1/2.2)),smoothstep(0,.16,uZ)); }"""
