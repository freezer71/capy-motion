// The sculpture: distances in head space. 1 unit = 10 cm, eyes at y = 0, face toward +z.
const COMMON = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D;
uniform vec4 uX;uniform float uTwist;float gN=9.,gR=9.,gL=0.;
#define SAD uX.x
#define OPEN uX.y
#define LID uX.z
#define FROWN uX.w
uniform float uT, uBlink, uSmile, uBrow, uSquint; uniform vec2 uGaze; uniform mat3 uHead; uniform vec3 uShift, uKey; uniform vec3 uCam; uniform float uFoc;
#define PIV vec3(0.,-.9,-.25)
float h11(float p){p=fract(p*.1031);p*=p+33.33;p*=p+p;return fract(p);}
float h13(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
vec3 h33(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.xxy+p.yxx)*p.zyx);}
float vn(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h13(i),h13(i+vec3(1,0,0)),f.x),mix(h13(i+vec3(0,1,0)),h13(i+vec3(1,1,0)),f.x),f.y),mix(mix(h13(i+vec3(0,0,1)),h13(i+vec3(1,0,1)),f.x),mix(h13(i+vec3(0,1,1)),h13(i+vec3(1,1,1)),f.x),f.y),f.z);}
const mat3 RT=mat3(.36,.48,-.8,-.8,.6,0.,.48,.64,.6);
vec2 wor(vec3 x){vec3 i=floor(x),f=fract(x);vec2 r=vec2(9.);for(int a=-1;a<2;a++)for(int b=-1;b<2;b++)for(int c=-1;c<2;c++){vec3 g=vec3(a,b,c),o=g+h33(i+g)-f;float d=dot(o,o);if(d<r.x)r=vec2(d,r.x);else if(d<r.y)r.y=d;}return sqrt(r);}
float fbm(vec3 p){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*vn(p);p=RT*p*2.03+7.1;a*=.5;}return s;}
float smin(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
float smax(float a,float b,float k){return -smin(-a,-b,k);}
float sph(vec3 p,vec3 c,float r){return length(p-c)-r;}
float ell(vec3 p,vec3 c,vec3 r){p-=c;float k0=length(p/r),k1=length(p/(r*r));return k0*(k0-1.)/max(k1,1e-4);}
float cap(vec3 p,vec3 a,vec3 b,float r1,float r2){vec3 q=p-a,d=b-a;float h=clamp(dot(q,d)/dot(d,d),0.,1.);return length(q-d*h)-mix(r1,r2,h);}
const vec3 EYE=vec3(.315,0.,.685);
// the almond of the lids: x from inner to outer corner
vec2 lids(float x){float u=clamp((x+.01)/.165,-1.,1.),c=1.-u*u;c=pow(max(c,0.),.8);
  float up=mix((.041+.017*LID)*c*(1.-.22*u-.2*SAD*u),-.036*c,uBlink)-.007*uSquint*c*(1.-uBlink), lo=-.043*c*(1.+.15*u)+.02*uSquint*c; return vec2(up,lo)+u*.012;}
float opening(vec3 q){vec2 l=lids(q.x);return max(max(max(q.y-l.x,l.y-q.y),-q.z),abs(q.x+.01)-.158);}
float jaw(vec3 p){return .085*OPEN*smoothstep(-.66,-.86,p.y)*smoothstep(-.3,.3,p.z);}
float mouthY(float x){return -.722-.012*OPEN+(1.5*uSmile-.35*SAD*(1.-uSmile))*x*x;}
float mouthD(vec3 p){float x=abs(p.x);return ell(vec3(x,p.y-mouthY(x),p.z),vec3(0,0,.93-.6*x*x),vec3(.165+.12*uSmile,.004+.05*OPEN,.2));}
float skin(vec3 p0){
  vec3 p=p0;p.y+=jaw(p0);float bw=uBrow*(1.+.12*sign(p.x)); p.x+=.012*sin(p.y*2.4+.6); float sx=p.x; p.x=abs(p.x); float sm=uSmile*smoothstep(.1,.35,p.x);
  float d=ell(p,vec3(0,.3,-.08),vec3(.735,.83,.98));
  d=smin(d,ell(p,vec3(0,-.36,.24),vec3(.585,.78,.62)),.25);
  d=smin(d,cap(p,vec3(.53,-.46,.02),vec3(.16,-1.,.6),.13,.15),.22);
  d=smin(d,ell(p,vec3(0,-1.,.72),vec3(.2,.15,.17)),.2);
  d=smin(d,ell(p,vec3(.43,-.22+.055*uSmile,.53+.045*uSmile),vec3(.19,.13,.17)+.022*uSmile),.26);   // cheekbone
  d=smin(d,cap(p,vec3(.1-.02*FROWN,.17+.05*bw+.045*SAD-.025*FROWN,.85),vec3(.5,.18+.065*bw-.02*SAD,.62),.07,.07),.14);                // brow
  d=smax(d,-ell(p,vec3(.86,.16,.62),vec3(.17,.3,.3)),.22);   // temple
  d=smax(d,-ell(p,vec3(.3,.01,.93),vec3(.19,.11,.15)),.14);                                        // socket
  d=smax(d,-ell(p,vec3(.17,.03,.93),vec3(.07,.09,.1)),.08);
  d=smin(d,ell(p,vec3(0,-.7,.72),vec3(.32,.25,.25)),.16);
  // nose
  d=smin(d,cap(p,vec3(.07,-.04,.82),vec3(.115,-.265,.865),.05,.066),.12);   // flank, fills the pit above the wing
  float n=cap(p,vec3(0,.13,.83),vec3(0,-.3,1.05),.062,.085);
  n=smin(n,ell(p,vec3(0,-.145,.965),vec3(.085,.1,.09)),.08);
  n=smin(n,ell(p,vec3(0,-.375,1.085),vec3(.108,.096,.108)),.09);
  n=smin(n,ell(p,vec3(.125,-.41,.965),vec3(.07,.076,.11)),.05);
  d=smin(d,n,mix(.1,.045,smoothstep(-.33,-.42,p.y)));
  d=smax(d,-ell(p,vec3(.066,-.482,1.02),vec3(.034,.034,.055)),.03);
  // fold from nose to mouth
  d=smax(d,-cap(p,vec3(.235,-.44,.885),vec3(.36+.04*uSmile,-.72+.03*uSmile,.79),.001,.005+.012*uSmile),.06);
  // mouth
  float my=-.715+1.5*uSmile*p.x*p.x*.8+.012*cos(p.x*16.);
  d=smin(d,cap(p,vec3(0,-.672,.955),vec3(.16+.1*uSmile,-.7+.085*uSmile,.885-.05*uSmile),.034-.008*uSmile,.014),.05);
  d=smin(d,cap(p,vec3(0,-.768-.008*uSmile,.95-.02*uSmile),vec3(.14+.1*uSmile,-.745+.085*uSmile,.885-.05*uSmile),.046-.014*uSmile,.018),.05);
  d=smax(d,-max(length(vec2((p.y-my),(p.z-1.)*.12))-.004,p.x-.23),.035);
  d=smax(d,-mouthD(p0),.022);
  // eyelids and bags
  vec3 q=p-EYE; float e=length(q);
  d=smin(d,max(e-.158,-q.z-.02),.045);
  d=smin(d,cap(p,vec3(.21,-.112,.8),vec3(.42,-.1,.735),.03,.022),.06);
  if(p.z>0.){float bl=p.y+.152-.25*(p.x-.31)*(p.x-.31)*4.;d+=.009*exp(-bl*bl*5000.)*smoothstep(.17,.04,abs(p.x-.31));}
  float cr=abs(length(q.xy-vec2(0,-.12))-.212);                                                    // crease above the lid
  if(q.y>0.&&q.z>0.) d+=.011*exp(-cr*cr*9000.)*smoothstep(.17,.1,abs(q.x));
  d=smax(d,-opening(q),.012);
  // age: crow's feet, forehead, frown lines, cheek creases
  vec2 c=p.xy-vec2(.465,-.005); float r=length(c),a=atan(c.y,c.x);
  float w=smoothstep(.015,.06,r)*smoothstep(.24,.1,r)*smoothstep(1.1,.7,abs(a+.1));
  d+=.0038*(1.+.6*uSmile)*w*pow(.5+.5*cos(a*9.+sin(r*30.)*.4),3.);
  float fy=p.y+.03*cos(sx*5.)+.012*sin(sx*13.);
  d+=.0085*(.8+1.3*bw+.5*SAD)*pow(.5+.5*cos((fy-.335-.02*bw)*64.),4.)*smoothstep(.27,.33,p.y)*smoothstep(.55,.3,p.x)*step(0.,p.z);
  d=smax(d,-cap(p,vec3(.05,.13,.94),vec3(.06,.27,.935),.002+.012*FROWN+.005*SAD,.002),.035);
  d=smax(d,-cap(p,vec3(.44,-.3,.76),vec3(.5,-.56,.62),.001,.001),.04);
  {float s=abs(p0.x+.335+.22*(p0.y-.2));d+=.006*exp(-s*s*9000.)*smoothstep(.36,.3,p0.y)*smoothstep(.04,.09,p0.y)*step(0.,p0.z);} // an old scar through the brow
  return d;}
float teeth(vec3 p){float x=abs(p.x);float d=ell(p,vec3(0,-.64,.6),vec3(.31,.26,.285));d=max(d,-(p.y+.745-.9*x*x+.006*sin(p.x*57.)));return d+.008*smoothstep(.2,.0,abs(fract(p.x/.062)-.5))*0.+.006*pow(abs(cos(p.x*50.)),.5)*-1.+.006;}
float ring(vec3 p){p-=vec3(-.775,-.475,-.06);return length(vec2(length(p.zy)-.075,p.x+.12*p.y))-.0125;}
float ear(vec3 p){p.x=abs(p.x);p-=vec3(.735,-.13,-.1);float cy=cos(.3),s=sin(.3);p.xz=mat2(cy,-s,s,cy)*p.xz;p.yz=mat2(.98,.2,-.2,.98)*p.yz;
  vec2 e=vec2(p.y,p.z);float w=.185-.05*smoothstep(0.,-.3,p.y);float rr=length(e/vec2(.3,w));
  float d=smax((rr-1.)*w,abs(p.x-.05*rr*rr+.02)-.022,.03); d=smin(d,length(vec2((rr-.93)*w,p.x-.045))-.024,.02);
  d=smin(d,length(vec2((length((e-vec2(-.03,.02))/vec2(.17,.1))-1.)*.1,p.x-.025))-.02,.025); d=smax(d,-ell(p,vec3(.04,-.05,.05),vec3(.06,.085,.055)),.03); d=smin(d,ell(p,vec3(.02,-.24,.04),vec3(.035,.07,.06)),.05);
  return d;}
float capH(vec3 p){return p.y-.27*p.z+.03*sin(p.x*2.+1.);}                                          // height measured along the hat
float ribA(vec3 p){return atan(p.x,p.z+.1)*34.;}
vec2 badge(vec3 p){return vec2((atan(p.x,p.z+.1)+.42)*.95,capH(p)-.475);}
float hat(vec3 p){float h=capH(p);vec3 q=p-vec3(.02,.4,-.1);
  float b=ell(q,vec3(0),vec3(.84,.96+.03*sin(p.x*4.),1.05)); float a=ribA(p),rib=abs(cos(a*.5));
  float top=max(b-.02*rib,.5-h); float sl=.018*sin(h*7.+3.*vn(p*2.5)); top+=sl*smoothstep(.6,.9,h);
  float cf=smax(abs(b-.035-.03*rib)-.045,abs(h-.475)-.185,.09);if(p.z>0.){vec2 g=abs(badge(p))-vec2(.135,.115);float bg=max(b-.135,length(max(g,0.))-.025);cf=min(cf,bg);} 
  return smin(top,cf,.03);}
float bodyN(vec3 p){float d=cap(p,vec3(0,-.8,-.2),vec3(0,-2.,-.35),.5,.6);return d;}
float collar(vec3 p){vec3 q=p-vec3(0,-1.55,-.16);q.yz=mat2(.97,.24,-.24,.97)*q.yz;float a=atan(q.x,q.z);float r=length(q.xz/vec2(1.,.98));
  float fold=.03*sin(q.y*9.+1.6*sin(a*2.+1.)); float rib=abs(cos(a*31.));
  return smax(abs(r-.67-.1*q.y*q.y-fold-.016*rib)-.085,abs(q.y)-.36,.14);}

// ---- the body, in world units: shoulders at -2.8, hips at -8.6, ground at -16.4
#define GROUND -16.4
uniform float uSway,uCurlR,uCurlL,uWide;uniform vec3 uSR,uER,uWR,uSL,uEL,uWL;uniform mat3 uHR,uHL;
vec3 unsway(vec3 w){float k=clamp((w.y+15.6)/13.,0.,1.);k=k*k*(3.-2.*k);w.x-=uSway*k;float a=uTwist*k,c=cos(a),s=sin(a);w.z+=.3;w.xz=vec2(c*w.x-s*w.z,s*w.x+c*w.z);w.z-=.3;return w;}
float coat(vec3 p){vec3 q=p;q.x=abs(q.x);float y=p.y;
  float d=cap(q,vec3(.3,-2.25,-.35),vec3(1.5,-2.78,-.4),.52,.56);
  float hem=smoothstep(-6.,-11.,y),a=mix(1.72,1.62,smoothstep(-3.5,-6.3,y))+.5*hem,bz=mix(1.12,1.14,smoothstep(-3.5,-6.5,y))+.28*hem;
  vec2 e=vec2(p.x,p.z+.3);float an=atan(e.x,e.y);
  float fold=.075*hem*sin(an*9.+1.3*sin(y*.5)+p.x)+.16*(vn(vec3(p.x*1.1+y*.35,y*.5,p.z*1.1))-.5)+.05*pow(.5+.5*sin(q.x*5.+y*1.15+4.*vn(p*.7)),3.)*smoothstep(-8.,-4.,y)+.03*sin(y*3.2+q.x*2.4+3.*vn(p*.9))*smoothstep(-8.4,-5.6,y)*smoothstep(-3.2,-5.2,y);
  float t=(length(e/vec2(a,bz))-1.)*bz*.95-fold;
  if(p.z>0.){ // placket, buttons, pockets
    float pk=smoothstep(.27,.24,abs(p.x-.06));t-=.035*pk;float by=mod(y+.35,1.45)-.725;{float bl=length(vec2(p.x-.06,by));t-=(.05*smoothstep(.135,.115,bl)-.02*smoothstep(.095,.07,bl)-.05*smoothstep(.022,.012,length(abs(vec2(p.x-.06,by))-.032)))*step(y,-2.9)*step(-9.6,y);}
    vec2 k=abs(vec2(q.x-1.02,y+8.15))-vec2(.5,.72);float bx=max(k.x,k.y);t-=.04*smoothstep(.03,-.02,bx);vec2 f=abs(vec2(q.x-1.02,y+7.55))-vec2(.54,.2);t-=.04*smoothstep(.03,-.01,max(f.x,f.y));
    t+=.05*smoothstep(.03,.0,abs(p.x-.3))*step(y,-9.7);}
  t-=.06*smoothstep(-.02,.03,y+4.35+.16*cos(q.x*1.7)-.05*sin(q.x*9.+p.z*3.));t-=.03*smoothstep(-10.62,-10.68,y);
  t=smax(t,abs(y+6.75)-4.35,.16);d=smin(d,t,.55);
  float r=length((p.xz-vec2(0,-.2))/vec2(1.,.95));float c=smax(abs(r-.95-.22*(p.y+2.))-.04,abs(p.y+1.93+.16*p.z)-.26,.07);c=max(c,-(abs(p.x)-.17-(-1.6-p.y)*.1)*step(0.,p.z));
  return smin(d,c,.06);}
float sleeve(vec3 p,vec3 S,vec3 E,vec3 W){vec3 u=normalize(E-S),f=normalize(W-E);float a=dot(p-S,u),b=dot(p-E,f);
  float wr=.028*sin(a*6.+2.*vn(p*1.7))*smoothstep(.6,2.6,a)+.034*sin(b*7.5+2.5*vn(p*1.9))*smoothstep(2.2,.2,b)*smoothstep(-1.4,-.2,b);
  float d=cap(p,S,E,.6,.5);float g=cap(p,E,W+f*.5,.5,.47);g-=.03*smoothstep(.04,.0,abs(b-2.02)-.2);g=smax(g,b-2.36,.07);g=max(g,-max(length(p-E-f*b)-.4,2.2-b));
  return smin(d,g,.16)+wr;}
// right hand: wrist at the origin, fingers along +y, palm toward +z, thumb on +x
float hand(vec3 p,float cu){gN=9.;gR=9.;
  float d=cap(p,vec3(0,-.75,0),vec3(0,.08,0),.25,.235);d=max(d,-p.y-.7);
  vec3 q=p-vec3(.0,.52,0.);q.z-=.1*q.x*q.x;vec3 b=abs(q)-vec3(.27+.06*smoothstep(-.4,.3,q.y),.37,.05);float pm=length(max(b,0.))+min(max(b.x,max(b.y,b.z)),0.)-.115;
  d=smin(d,pm,.2);d=smin(d,ell(p,vec3(.24,.32,.13),vec3(.17,.3,.14)),.12);d=smin(d,ell(p,vec3(-.24,.38,.1),vec3(.12,.32,.1)),.1);
  for(int i=0;i<4;i++){float k=float(i),x=-.305+.205*k;float len=i==0?.6:i==1?.77:i==2?.84:.75;float r=i==0?.084:.098;
    vec3 a=vec3(x,.9+(i==0?-.07:i==3?-.01:.03),0.);float sp=(k-1.6)*mix(.105,.02,cu),c=cu*(1.18-.12*k);
    for(int j=0;j<3;j++){float an=c*(j==0?.55:j==1?1.5:2.1)+.05;float L=len*(j==0?.46:j==1?.3:.24);vec3 e=a+vec3(sin(sp),cos(an)*cos(sp),sin(an))*L;
      float s=cap(p,a,e,r*(1.-.07*float(j)),r*(.95-.08*float(j)));s=smin(s,sph(p,a+vec3(0,0,-.01),r*.99),.05);d=smin(d,s,j==0?.075:.022);vec3 dr=normalize(e-a),bk=normalize(vec3(0,dr.z,-dr.y));
      if(j==2){vec3 g=p-mix(a,e,.86)-bk*r*.5;float nl=ell(vec3(g.x,dot(g,dr),dot(g,bk)),vec3(0),vec3(.064,.1,.052)*(r/.098));gN=min(gN,nl);d=min(d,nl);}
      if(j==0&&i==1&&gL>.5){vec3 g=p-mix(a,e,.52);float al=dot(g,dr);float rg=length(vec2(length(g-dr*al)-r*1.0,al*.6))-.021;gR=rg;d=min(d,rg);}
      a=e;}}
  vec3 t0=vec3(.25,.2,.1),t1=vec3(.5-.08*cu,.56,.2+.12*cu),t2=vec3(.62-.16*cu,.86,.24+.2*cu),t3=vec3(.67-.25*cu,1.1,.23+.28*cu);
  float t=smin(cap(p,t0,t1,.155,.12),cap(p,t1,t2,.118,.105),.04);t=smin(t,cap(p,t2,t3,.108,.085),.03);d=smin(d,t,.09);{vec3 dr=normalize(t3-t2),bk=normalize(vec3(.55,-.1,-.75));bk=normalize(bk-dr*dot(bk,dr));vec3 sd=cross(dr,bk),g=p-mix(t2,t3,.92)-bk*.052;float nl=ell(vec3(dot(g,sd),dot(g,dr),dot(g,bk)),vec3(0),vec3(.075,.105,.05));gN=min(gN,nl);d=min(d,nl);}
  if(p.z>0.&&p.y>0.&&p.y<1.){float l1=abs(p.y-.74-.22*p.x+.5*p.x*p.x),l2=abs(p.y-.56-.35*p.x),l3=abs(length(p.xy-vec2(.36,.2))-.33);float w=smoothstep(.4,.28,abs(p.x));d+=.012*(1.-.8*cu)*w*(exp(-l1*l1*2500.)+exp(-l2*l2*2500.)*.8+exp(-l3*l3*2500.));}return d;}
vec3 inR(vec3 p){return (p-uWR)*uHR;} vec3 inL(vec3 p){p.x=-p.x;return (p-uWL)*uHL;}
vec3 stance(vec3 p){if(p.x>0.){float k=smoothstep(-10.6,-15.2,p.y);p.z-=.75*k;p.x=max(p.x-.28*k,.0);}return p;}
float leg(vec3 p){p=stance(p);p.x=abs(p.x);vec3 K=vec3(.92,-12.3,-.05),A=vec3(1.02,-15.4,-.35);float d=smin(cap(p,vec3(.78,-8.9,-.3),K,.92,.66),cap(p,K,A,.66,.5),.2);
  return d+.035*sin(p.y*4.6+2.6*vn(p*1.3))*smoothstep(-10.,-12.2,p.y);}
float boot(vec3 p){p=stance(p);p.x=abs(p.x);vec3 A=vec3(1.02,-15.35,-.35);float s=cap(p,vec3(.95,-13.1,-.16),A,.74,.56);s=smax(s,p.y+13.05,.08);s=min(s,max(length(vec2(length(p.xz-vec2(.95,-.16))-.72,p.y+13.1))-.07,-1.));
  vec3 q=p-vec3(1.02,-15.9,-.45);float c=cos(.2),n=sin(.2);q.xz=mat2(c,n,-n,c)*q.xz;
  float f=cap(q*vec3(1.,1.,1.),vec3(0,.05,-.1),vec3(0,-.1,1.75),.56,.47);f=smin(s,f,.4)+.022*sin(p.y*7.)*smoothstep(-15.7,-15.1,p.y)*smoothstep(-13.9,-14.9,p.y);
  f=smax(f,GROUND+.02-p.y,.05);vec2 so=vec2(length(vec2(q.x,q.z-clamp(q.z,-.1,1.75)))-.6,abs(p.y-GROUND-.13)-.13);f=min(f,length(max(so,0.))+min(max(so.x,so.y),0.)-.02);return f;}
float post(vec3 p){vec3 q=p-vec3(5.6,-14.2,-3.2);float r=length(q.xz);float d=smax(r-.78-.04*vn(vec3(atan(q.x,q.z)*5.,q.y*.5,1.)),abs(q.y)-2.3,.12);
  for(int i=0;i<3;i++){float y=q.y-.55-.3*float(i)+.05*sin(atan(q.x,q.z)+float(i)*2.);d=min(d,length(vec2(r-.9,y))-.16);}return d;}
vec3 toHead(vec3 p){return (p-uShift-PIV)*uHead+PIV;}   // transpose(uHead)*p
vec3 fromHead(vec3 p){return uHead*(p-PIV)+PIV+uShift;}
// 1 skin 2 eye 3 hat 4 collar 5 coat
vec2 mapw(vec3 w){vec3 p=toHead(w);vec2 r=vec2(1e3,0);float bd=1e3,c; // bd: distance to a box not opened yet; never a surface
  float far=length(p)-1.55;
  if(far<.15){float d=smin(skin(p),ear(p),.07);r=vec2(d,1.);
    vec3 q=vec3(abs(p.x+.012*sin(p.y*2.4+.6)),p.yz)-EYE;float e=length(q)-.136;if(e<r.x)r=vec2(e,2.);e=teeth(p);if(e<r.x)r=vec2(e,10.);e=ring(p);if(e<r.x)r=vec2(e,11.);
    float h=hat(p);if(h<r.x)r=vec2(h,3.);} else bd=far;
  vec3 u=unsway(w);
  if(w.y<-.3){c=smax(bodyN(u),-1.5-u.y,.05);if(c<r.x)r=vec2(c,1.);}
  if(w.y<-.75){if(w.y>-2.9){c=collar(u);if(c<r.x)r=vec2(c,4.);}
    if(w.y>-12.2){c=coat(u);if(c<r.x)r=vec2(c,5.);}else bd=min(bd,-11.-w.y);
    if(w.y<-9.){c=leg(u);if(c<r.x)r=vec2(c,7.);c=boot(u);if(c<r.x)r=vec2(c,8.);}else bd=min(bd,w.y+9.5);
    if(w.x>3.4){c=post(w);if(c<r.x)r=vec2(c,9.);}else bd=min(bd,4.4-w.x);} else bd=min(bd,w.y+1.);
  vec3 m=vec3(-u.x,u.yz);
  for(int i=0;i<2;i++){vec3 P=i==0?u:m,S=i==0?uSR:uSL,E=i==0?uER:uEL,W=i==0?uWR:uWL;
    float g=min(cap(P,S,E,.7,.6),cap(P,E,W,.6,.58));if(g<.35){g=sleeve(P,S,E,W);float k=mix(.02,.6,smoothstep(1.7,.2,length(P-S)));float z=r.y>4.5&&r.y<5.5?smin(r.x,g,k):min(r.x,g);if(z<r.x)r=vec2(z,g<r.x?5.:r.y);}else bd=min(bd,g);
    vec3 q=i==0?inR(u):inL(u);g=length(q-vec3(.05,.6,.1))-1.45;if(g<.15){gL=float(i);g=hand(q,i==0?uCurlR:uCurlL);if(g<r.x)r=vec2(g,6.);}else bd=min(bd,g);}
  return bd<r.x?vec2(max(bd,.02),0.):r;}
float shadowL(vec3 o,vec3 l,float k){float t=.04,s=1.;for(int i=0;i<60;i++){vec2 m=mapw(o+l*t);float d=m.x;if(m.y>.5)s=min(s,.5+.5*k*d/t);if(s<0.)break;t+=clamp(d*.85,.03,.9);if(t>22.)break;}s=clamp(s,0.,1.);return s*s*(3.-2.*s);}
float shadow(vec3 o,vec3 l,float k){float t=.03,s=1.;for(int i=0;i<30;i++){vec2 m=mapw(o+l*t);float d=m.x;if(m.y>.5)s=min(s,.5+.5*k*d/t);if(s<0.)break;t+=clamp(d*.8,.02,.2);if(t>3.)break;}s=clamp(s,0.,1.);return s*s*(3.-2.*s);}
// where the beard grows (head space)
float beardMask(vec3 p){float x=abs(p.x),ln=-.6+(x-.22)*1.05+.09*(vn(p*9.)-.5); float m=mix(smoothstep(ln+.1,ln-.14,p.y),1.,smoothstep(.3,.12,p.z)*smoothstep(.3,.2,p.y))*smoothstep(-.2,-.05,p.z)*smoothstep(-1.45,-1.25,p.y);
  float lip=length((p.xy-vec2(0,-.752+.012*uSmile+uSmile*1.3*x*x-.035*OPEN))/vec2(.215+.1*uSmile,.088-.026*uSmile+.034*OPEN));return m*smoothstep(.9,1.15,lip);}
const vec3 RIM=vec3(.72,.28,-.62);
`;
