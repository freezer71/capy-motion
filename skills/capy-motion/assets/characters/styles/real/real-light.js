const VQ = `#version 300 es
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0,1);}`;
// One pixel = one hair: its root on the sculpture, its normal, its kind.
const ROOTS = COMMON + `layout(location=0)out vec4 o0;layout(location=1)out vec4 o1;uniform int uW;
vec3 nor(vec3 p){vec2 e=vec2(.004,0);return normalize(vec3(skin(p+e.xyy)-skin(p-e.xyy),skin(p+e.yxy)-skin(p-e.yxy),skin(p+e.yyx)-skin(p-e.yyx)));}
void main(){int id=int(gl_FragCoord.y)*uW+int(gl_FragCoord.x);vec3 h=h33(vec3(float(id%997),float(id/997),3.)),g=h33(vec3(float(id/991),float(id%991),11.));
 float f=float(id)/float(uW*uW);float kind,ok=1.;vec3 o,d;float sgn=g.z<.5?-1.:1.;
 if(f<.6){kind=1.;float a=(h.x*2.-1.)*2.,e=mix(-1.45,.45,h.y);d=-vec3(sin(a)*cos(e),sin(e),cos(a)*cos(e));o=vec3(0,-.5,.1)-d*1.6;}
 else if(f<.7){kind=2.;o=vec3(sgn*(.33*pow(h.x,1.15)),0,2.);float x=abs(o.x);o.y=-.515-.95*x*x-h.y*.105+.02*(g.x-.5)+uSmile*(.9*x*x+.022);o.x+=(g.y-.5)*.035;d=vec3(0,0,-1);}
 else if(f<.725){kind=3.;float u=h.x+.12*(g.x-.5);float sx=sgn;o=vec3(sgn*mix(.1,.54,u),0,2.);o.y=.165+.06*uBrow*(1.+.12*sgn)+SAD*mix(.06,-.03,u)-FROWN*.035*(1.-u)+.085*sin(u*2.3)-.03*u+(h.y+g.y-1.)*.066*(1.-.5*u)*smoothstep(-.12,.25,u);d=vec3(0,0,-1);}
 else if(f<.83){kind=4.;float a=sgn*mix(1.25,3.1,h.x);o=vec3(sin(a)*2.,mix(-.75,.35,h.y),cos(a)*2.-.1);d=normalize(vec3(0,o.y,-.1)-o);}
 else if(f<.83045){kind=5.;float x=(h.x*2.-1.)*.145;bool up=h.y<.82;vec2 l=lids(x);vec3 q=vec3(x,up?l.x:l.y,0);q.z=sqrt(max(.157*.157-dot(q.xy,q.xy),0.));o=EYE+q;o.x*=sgn;d=vec3(0);o1=vec4(normalize(q*vec3(sgn,1,1)),up?5.:5.5);o0=vec4(o,g.x);return;}
 else {kind=6.;float a=h.x*6.283,e=mix(-.1,1.5,h.y);d=-vec3(sin(a)*cos(e),sin(e),cos(a)*cos(e));o=vec3(0,.3,-.1)-d*2.2;}
 float t=0.;vec3 p=o;for(int i=0;i<48;i++){p=o+d*t;float s=kind>5.5?hat(p):skin(p);if(abs(s)<.0008)break;t+=s*.85;}
 if(kind<1.5){float bm=beardMask(p);ok=step(h.z*.98+.015,pow(bm,2.6));o1.w=0.;if(abs(p.x)<.3&&p.y>-.66&&p.y<-.4)ok=0.;}
 else if(kind<2.5){}
 else if(kind<3.5){if(abs(p.x+.335+.22*(p.y-.2))<.02+.01*g.x)ok=0.;}
 else if(kind>3.5&&kind<4.5){float hh=capH(p);ok=step(hh,.33)*step(pow(h.z,.35),1.-smoothstep(-.02,.46-.16*smoothstep(.15,-.15,p.y),p.z+.1*(vn(p*11.)-.5)))*step(-.72+.3*g.y,p.y)*(p.z>-.2&&p.y<-.2&&p.z<.0?0.:1.);}
 if(kind<1.5&&OPEN>0.){p.y-=jaw(p)*.9;for(int i=0;i<3;i++)p-=nor(p)*skin(p);}
 vec3 n;if(kind>5.5){vec2 bg=abs(badge(p));if(p.z>0.&&bg.x<.165&&bg.y<.145)ok=0.;vec2 e=vec2(.004,0);n=normalize(vec3(hat(p+e.xyy)-hat(p-e.xyy),hat(p+e.yxy)-hat(p-e.yxy),hat(p+e.yyx)-hat(p-e.yyx)));}else n=nor(p);
 o0=vec4(p,g.x);o1=vec4(n,ok*kind);}`;
const HAIRV = COMMON + `uniform sampler2D uR0,uR1;uniform int uW,uSeg;uniform vec2 uRes;out vec3 vC;
float S,K;vec3 R,N,H,G;float L;
vec3 curve(float s){vec3 down=vec3(0,-1,0),p=R;float sg=sign(R.x);
 vec3 cell=floor(R/.075),cj=(cell+.2+.6*h33(cell+5.))*.075;vec3 toC=cj-R;toC-=N*dot(toC,N);float cr=h13(cell+9.);
 float wind=.5+.5*sin(uT*1.7+R.x*2.+R.y*1.3)+.35*sin(uT*4.1+R.x*5.+cr*3.);
 if(K<1.5){vec3 f=normalize(vec3(-R.x*.38*smoothstep(-.5,-1.1,R.y)+.1*(cr-.5),-1.,.16+.25*(cr-.5)));float k=dot(f,N);if(k<0.)f=normalize(f-N*k*1.);
  p+=N*L*.3*sin(s*1.75)+f*L*s;p+=toC*1.05*pow(s,.8);float ph=cr*40.;vec3 side=normalize(cross(f,N));
  p+=side*(.03*sin(ph+s*L*19.)*s+(H.x-.5)*.13*s*s)+N*(.026*cos(ph+s*L*17.)*s+(H.y-.5)*.12*s*s);p+=vec3(.05,.004,.0)*wind*s*s*L;}
 else if(K<2.5){float x=abs(R.x);vec3 f=normalize(vec3(clamp(R.x/.07,-1.,1.)*mix(.12,1.05,smoothstep(0.,.17,x))+(H.y-.5)*.35*smoothstep(.06,.0,x),-1.+.1*cr,.12));f=normalize(f-N*min(dot(f,N),0.));p+=N*L*mix(.34,.2,smoothstep(.1,.3,x))*sin(s*2.1)+f*L*s;p+=toC*1.1*s*smoothstep(.0,.08,x);p.y+=L*(.12+.75*uSmile)*s*s*smoothstep(.06,.3,x);p+=(H-.5)*.085*s*s;}
 else if(K<3.5){float x=(abs(R.x)-.11)/.42;vec3 f=normalize(vec3(sg*mix(.35,1.,smoothstep(0.,.4,x)),mix(.9,-.15,smoothstep(0.,.7,x))+(H.x-.5)*.9,.1));f=normalize(f-N*dot(f,N));p+=N*L*.45*sin(s*1.9)+f*L*s;p.y-=L*.25*s*s;p+=(H-.5)*.03*s*s;}
 else if(K<4.5){vec3 f=normalize(vec3(sg*.12,-1.,-.45));f=normalize(f-N*dot(f,N)*.9);p+=N*L*.25*sin(s*2.6)+f*L*s+toC*.8*s;p+=(H-.5)*.06*s*s;p+=N*.02*sin(cr*30.+s*8.)*s;}
 else if(K<5.8){float u=K<5.2?1.:-1.;vec3 f=normalize(N+vec3(N.x*.6,0,0));p+=f*L*s+vec3(0,u*mix(1.,-.3,uBlink*step(0.,u)),0)*L*(.75*s*s+.1*s);}
 else {vec3 f=normalize(h33(R*91.)-.5);p+=(N*.9+f*.7)*L*s+(H-.5)*L*1.6*s*s;}
 return p;}
vec4 proj(vec3 w){vec3 v=w-uCam;float z=-v.z;return vec4(v.xy*uFoc*vec2(uRes.y/uRes.x,1.),0.,z);}
void main(){ivec2 t=ivec2(gl_InstanceID%uW,gl_InstanceID/uW);vec4 a=texelFetch(uR0,t,0),b=texelFetch(uR1,t,0);R=a.xyz;N=b.xyz;K=b.w;gl_Position=vec4(2,2,2,1);if(K<.5)return;
 H=h33(vec3(t,1.));G=h33(vec3(t,7.));S=float(gl_VertexID/2)/float(uSeg);float side=float(gl_VertexID&1)*2.-1.;float wd=.0015;
 if(K<1.5)L=${LOOK.beard.toFixed(3)}*mix(.12,.5,smoothstep(-.3,-1.02,R.y))*(.65+.55*H.z)*smoothstep(-.25,.15,R.z+.1)*mix(.3,1.,smoothstep(.25,.95,beardMask(R)));else if(K<2.5){L=mix(.115,.25,smoothstep(0.,.24,abs(R.x)))*(.45+.75*H.z)*(1.-.62*uSmile*smoothstep(.3,.05,abs(R.x)));}else if(K<3.5){L=.12*(.45+.8*H.z)*smoothstep(-.1,.3,(abs(R.x)-.08)/.3+.2*H.x);wd=.0017;}else if(K<4.5)L=.24*(.6+.6*H.z)*mix(1.,.35,smoothstep(.1,.35,R.z));else if(K<5.8){L=K<5.2?.034*(.5+.7*H.z)*(.7+.5*G.z):.011;wd=.0012;}else{L=.045*H.z*H.z*H.z+.008;wd=.0008;}
 vec3 p0=curve(S),p1=curve(S+.02),w0=fromHead(p0),w1=fromHead(p1);vec3 T=normalize(w1-w0),V=normalize(uCam-w0);
 float px=1.1*length(uCam-fromHead(R))/(uFoc*uRes.y),keep=clamp(wd*1.6/px,.12,1.);if(h13(vec3(t,21.))>keep)return;wd=max(wd,px*.75);wd*=mix(1.,.1,S*S)*(.7+.6*G.x);w0+=normalize(cross(T,V))*side*wd;
 gl_Position=proj(w0);gl_Position.z=(gl_Position.w/90.*2.-1.)*gl_Position.w;
 // light on a fibre
 vec3 Nw=uHead*N;vec3 base;float u=G.y;vec3 cell=floor(R/.075);float cr=h13(cell+9.);
 float dark=K<1.5?${LOOK.darkHair.toFixed(3)}+.35*smoothstep(-.55,-.2,R.y):K<2.5?.22:K<3.5?.42:.5;
 base=u<dark?mix(${V3(LOOK.hair[0])},${V3(LOOK.hair[1])},G.z):mix(${V3(LOOK.hair[2])},${V3(LOOK.hair[3])},G.z);base*=mix(.7,1.12,cr);{vec3 fc=floor(R/.042);float fl=step(.955,h13(fc+3.));if(K<3.5)base=mix(base,vec3(.8,.86,.95),fl*smoothstep(.35,.75,S)*.85);}if(K>4.8&&K<5.8)base=vec3(.11,.085,.065);if(K>5.8)base=${V3(LOOK.hat)}*2.;
 float occ=K<1.5?mix(.13,1.,pow(S,.75)):K<2.5?mix(.22,1.,pow(S,.6)):K<3.5?mix(.35,1.,S):mix(.3,1.,S); if(K<1.5)occ*=mix(1.,.8,smoothstep(-.72,-.8,R.y)*smoothstep(.3,.1,abs(R.x))*smoothstep(-.95,-.8,R.y)*.6);
 float sh=K>4.8&&K<5.8?1.:shadow(w0+Nw*.05+uKey*.06,uKey,9.);
 vec3 c=vec3(0);vec3 hv;float tl,th;
 tl=dot(T,uKey);float df=sqrt(max(1.-tl*tl,0.))*smoothstep(-.45,.6,dot(Nw,uKey)+.25*S);hv=normalize(uKey+V);th=dot(T,hv);
 c+=KEYC*sh*(base*df*.75+mix(vec3(.5),base,.5)*.16*pow(max(1.-th*th,0.),60.)*smoothstep(-.2,.4,dot(Nw,uKey)));
 vec3 rl=normalize(RIM);tl=dot(T,rl);hv=normalize(rl+V);th=dot(T,hv);float back=smoothstep(-.25,.55,dot(Nw,rl)+.2*S);
 c+=RIMC*back*(base*sqrt(max(1.-tl*tl,0.))*.55+.16*pow(max(1.-th*th,0.),30.));
 c+=base*(mix(GNDC,SKYC,.5+.5*Nw.y)*.9);
 vC=c*occ;}`.replace(/KEYC/g,'vec3(3.15,2.5,1.9)').replace(/RIMC/g,'vec3(1.1,1.7,2.5)').replace(/SKYC/g,'vec3(.34,.44,.58)').replace(/GNDC/g,'vec3(.12,.11,.11)');
const HAIRF = `#version 300 es
precision highp float;in vec3 vC;out vec4 o;void main(){o=vec4(vC,1);}`;
const SCENE = COMMON + `out vec4 o;uniform vec2 uRes;
#define KEYC vec3(3.15,2.5,1.9)
#define RIMC vec3(1.1,1.7,2.5)
#define SKYC vec3(.34,.44,.58)
#define GNDC vec3(.12,.11,.11)
vec3 seg(vec3 p,vec3 A,vec3 B,vec3 X){vec3 y=normalize(B-A),x=normalize(X-y*dot(X,y)),z=cross(x,y);p-=A;return vec3(dot(p,x),dot(p,y),dot(p,z));}
vec3 cloth(vec3 w,float m,out float arm){arm=0.;if(m<3.5)return toHead(w);vec3 u=unsway(w);if(m<4.5||m>5.5)return u;
 vec3 q=vec3(abs(u.x),u.yz);float side=sign(u.x);bool R=u.x<0.;vec3 S=R?uSR:uSL,E=R?uER:uEL,W=R?uWR:uWL,X=R?uHR[0]:uHL[0];vec3 P=R?u:vec3(-u.x,u.yz);
 float a=cap(P,S,E,.62,.5),b=cap(P,E,W,.5,.47);if(min(a,b)>.12||length(P-S)<.75)return u;arm=1.;
 vec3 N=cross(normalize(E-S),vec3(0,0,1));return (a<b?seg(P,S,E,N)+vec3(9.,0.,0.):seg(P,E,W,X)+vec3(9.,20.,0.))*vec3(1.,1.,1.)+vec3(side*30.,0.,0.);}
float detail(vec3 w,float m){float d=mapw(w).x;vec3 p=toHead(w);
 if(m<1.5){vec3 q=p*vec3(1,1,1);float nose=smoothstep(.32,.05,length(p-vec3(0,-.33,1.05)));vec3 r=RT*q;
  vec2 c=wor(r*42.),c2=wor(r*95.+3.);float ch=smoothstep(.75,.35,abs(p.x))*smoothstep(.1,-.15,p.y);
  d+=.0013*(.35+.9*ch+.9*nose)*smoothstep(.34,.08,c.x)-.0005*smoothstep(0.,.4,c2.y-c2.x)+.005*(fbm(r*15.)-.5);}
 else if(m<3.5&&m>2.5&&p.z>0.&&abs(badge(p).x)<.15&&abs(badge(p).y)<.13){vec2 g=badge(p);d+=.003*vn(p*60.)+.006*smoothstep(.012,.0,abs(max(abs(g.x)-.12,abs(g.y)-.1)))*step(.4,fract((g.x+g.y)*22.));}
 else if(m<3.5&&m>2.5){float a=ribA(p),h=capH(p)*58.;float v=abs(fract(h+abs(fract(a/3.1416)-.5)*1.6)-.5);d+=.011*smoothstep(.2,.5,v)+.004*vn(p*70.);}
 else if(m>3.5&&m<4.5){vec3 uu=unsway(w);float a=atan(uu.x,uu.z+.16)*31.,h=uu.y*46.;float v=abs(fract(h+abs(fract(a/3.1416)-.5)*1.5)-.5);d+=.012*smoothstep(.2,.5,v)+.004*vn(uu*60.);}
 else if(m>4.5&&m<5.5){d+=.004*fbm(w*26.)*(1.-.7*uWide);{vec3 u=unsway(w);vec3 q=vec3(u.x*1.25+u.y*.3*clamp(u.x*1.5,-1.,1.),u.y*.42,u.z*1.25);float a1=2.*vn(RT*q*.95+3.)-1.,a2=2.*vn(q*vec3(1.6,2.6,1.6)+9.)-1.;float r=1.-sqrt(a1*a1+.012),r2=1.-sqrt(a2*a2+.02);d-=(.07*r*r*r+.022*r2*r2*r2)*smoothstep(-1.9,-3.,w.y);float ar;vec3 cp=cloth(w,m,ar);vec2 c=wor(cp*16.);float rd=.36*smoothstep(.5,.75,vn(cp*2.3+4.));d-=.0075*sqrt(max(0.,1.-pow(c.x/max(rd,.01),2.)))*step(.05,rd);}}
 else if(m>5.5&&m<6.5){vec3 u=unsway(w);vec3 q=u.x<0.?inR(u):inL(u);q=RT*q;vec2 c=wor(q*38.);d+=.008*(fbm(q*7.)-.5)-.0007*smoothstep(0.,.4,c.y-c.x);}
 else if(m>6.5&&m<7.5)d+=.012*vn(w*30.);else if(m>8.5)d+=.05*fbm(w*vec3(7.,1.2,7.));
 return d;}
vec3 nrm(vec3 p,float m,float e){vec2 k=vec2(1,-1);return normalize(k.xyy*detail(p+k.xyy*e,m)+k.yyx*detail(p+k.yyx*e,m)+k.yxy*detail(p+k.yxy*e,m)+k.xxx*detail(p+k.xxx*e,m));}
float ao(vec3 p,vec3 n){float s=0.,w=1.;for(int i=1;i<6;i++){float h=.035*float(i*i)*.42+.01;vec2 m=mapw(p+n*h);s+=m.y<.5?0.:w*(h-m.x);w*=.62;}return clamp(1.-2.6*s,0.,1.);}
float ggx(vec3 n,vec3 v,vec3 l,float r,float f0){vec3 h=normalize(v+l);float a=r*r,nh=max(dot(n,h),0.),nl=max(dot(n,l),0.),nv=max(dot(n,v),.05),d=nh*nh*(a*a-1.)+1.;float D=a*a/(3.1416*d*d),k=a*.5,G=1./((nl*(1.-k)+k)*(nv*(1.-k)+k));return D*G*.25*(f0+(1.-f0)*pow(1.-max(dot(v,h),0.),5.))*nl;}
vec3 wood(vec3 p,out float gap){float x=p.x/1.7,id=floor(x),f=abs(fract(x)-.5);gap=smoothstep(.5,.478,f);float g=fbm(vec3(p.x*7.,p.z*.55+id*9.,id)),k=h11(id+40.);
 vec3 c=mix(vec3(.075,.06,.05),vec3(.2,.165,.135),g)*(.7+.6*k);float nail=smoothstep(.07,.04,length(vec2((f-.36)*1.7,mod(p.z+3.*k,6.)-3.)));c*=1.-.7*nail;
 float sn=smoothstep(.5,.68,fbm(vec3(p.xz*.55,3.))+.12*vn(p*9.));return mix(c*mix(.12,1.,gap),vec3(.55,.6,.68),sn*.75*mix(.5,1.,gap));}
vec3 sky(vec2 u){ // a dull sea, far behind and out of focus
 float hz=-.12;vec3 c=mix(vec3(.40,.40,.40),vec3(.07,.115,.17),smoothstep(hz,1.1,u.y));c+=vec3(.75,.42,.2)*exp(-pow(length((u-vec2(-1.15,.05))*vec2(.8,1.7)),2.)*2.4);
 float cl=fbm(vec3(u*vec2(1.1,2.4)+vec2(uT*.012,0),2.));c*=.62+.75*cl;
 float dy=max(hz-u.y,.004)/5.9;vec2 sq=vec2(u.x/5.9,1.)/dy;float wf=smoothstep(.004,.05,dy);float wd=fbm(vec3(sq.x*.9+uT*.15,sq.y*2.2-uT*.5,uT*.25));
 vec3 s=mix(vec3(.12,.16,.19),vec3(.025,.045,.062),smoothstep(hz,-1.,u.y));float wv=fbm(vec3(u.x*1.6+uT*.03,(u.y-hz)*9./(1.+3.*(hz-u.y)),uT*.12));s*=.75+.5*wv;s*=mix(1.,.35+1.35*wd,uWide*wf);s+=vec3(.16,.2,.24)*smoothstep(.62,.8,wd)*uWide*wf;s+=vec3(.35,.19,.09)*exp(-pow((u.x+1.15)*1.6,2.))*(.35+.65*smoothstep(.3,.8,wv));
 return mix(s,c,smoothstep(hz-.05,hz+.05,u.y));}
void main(){vec2 u=(gl_FragCoord.xy*2.-uRes)/uRes.y;vec3 rd=normalize(vec3(u/uFoc,-1.)),ro=uCam;vec3 col=sky(u/uFoc*5.9);float t=0.,m=0.;bool hit=false;
 vec3 b0=(vec3(-5.4,GROUND,-4.6)-ro)/rd,b1=(vec3(7.,2.6,5.2)-ro)/rd,mi=min(b0,b1),ma=max(b0,b1);t=max(max(mi.x,max(mi.y,mi.z)),0.);float te=min(ma.x,min(ma.y,ma.z));float px=1./(uFoc*uRes.y);
 if(t<te)for(int i=0;i<200;i++){vec2 r=mapw(ro+rd*t);m=r.y;if(r.x<max(.0007,t*px*.7)&&m>.5){hit=true;break;}t+=max(r.x*.72,.0005);if(t>te)break;}
 gl_FragDepth=1.;
 if(hit){vec3 w=ro+rd*t,p=toHead(w),v=-rd;gl_FragDepth=-rd.z*t/90.;vec3 n=nrm(w,m,max(m<1.5?.0016:.0025,t*px*1.6)),l=uKey,rl=normalize(RIM);
  float A=ao(w,n),sh=m<4.5?shadow(w+n*.012,l,7.):shadowL(w+n*.03,l,8.),sr=shadow(w+n*.012,rl,8.),nl=dot(n,l),nr=dot(n,rl);vec3 amb=mix(GNDC,SKYC,.5+.5*n.y)*A;
  if(m<1.5){vec3 q=vec3(abs(p.x),p.yz);float f=fbm(p*7.),f2=vn(RT*p*24.+1.8*vn(RT*p*37.));
   vec3 al=mix(${V3(LOOK.skin[0])},${V3(LOOK.skin[1])},f);
   float red=smoothstep(.28,.06,length(p-vec3(0,-.37,1.07)))+.75*smoothstep(.3,.05,length((q-vec3(.42,-.22,.7))*vec3(1,1.4,1)))+.8*smoothstep(.66,.8,q.x)*smoothstep(.1,-.1,p.y);
   al=mix(al,vec3(.47,.185,.14),clamp(red*(.42+.55*f),0.,.72));al*=mix(1.,.62,smoothstep(.62,.8,f2)*smoothstep(.45,.6,f)*.8);
   al=mix(al,vec3(.36,.19,.15),.5*smoothstep(.2,.1,length((q-EYE-vec3(0,-.03,.1))*vec3(.9,1.3,1.))));
   float vein=smoothstep(.035,.0,abs(vn(p*28.+4.*vn(p*9.))-.5))*clamp(red,0.,1.);al=mix(al,vec3(.4,.07,.07),vein*.3);
   float lip=smoothstep(1.15,.8,length((p.xy-vec2(0,-.735+uSmile*1.2*p.x*p.x-.03*OPEN))/vec2(.2+.11*uSmile,.07+.035*OPEN)))*step(.6,p.z);al=mix(al,vec3(.45,.165,.14)*(.8+.4*vn(p*vec3(90.,14.,20.))),lip*.85);float mo=smoothstep(.0,-.02,mouthD(p)-.012)*smoothstep(.955-.25*p.x*p.x,.9-.25*p.x*p.x,p.z);al*=mix(vec3(1),vec3(.16,.05,.05),mo);
   {float s=abs(p.x+.335+.22*(p.y-.2));al=mix(al,vec3(.66,.43,.36),.7*smoothstep(.016,.004,s)*smoothstep(.36,.3,p.y)*smoothstep(.04,.09,p.y)*step(0.,p.z));}
   float stb=smoothstep(.2,.1,wor(p*64.).x)*smoothstep(-.02,-.3,p.y)*smoothstep(.1,.5,q.x);al*=1.-.45*stb;
   float bd=beardMask(p);al*=mix(1.,.3,bd);al*=mix(1.,.5,smoothstep(-.47,-.56,p.y)*smoothstep(.36,.2,q.x)*smoothstep(-.7,-.6,p.y)*step(.6,p.z));
   vec3 nb=nrm(w,9.,.02);nb=normalize(mix(n,nb,.6));float nb1=dot(nb,l);vec3 wr=vec3(.3,.17,.12);vec3 df=max((vec3(nb1)+wr)/(1.+wr),0.);df=mix(df,vec3(max(nl,0.)),vec3(.35,.6,.7));
   vec3 ss=pow(vec3(sh),vec3(.8,1.02,1.1));col=al*(KEYC*df*ss*.82+RIMC*max((nr+.15)/1.15,0.)*sr*.7+amb*1.05);
   float ro1=mix(.5,.4,lip+smoothstep(.3,.1,length(p-vec3(0,-.3,1.))));ro1+=.12*(f2-.5);
   float sp=ggx(n,v,l,ro1,.03)*.8+ggx(n,v,l,.27,.03)*.16;col+=KEYC*sp*sh*(1.-.8*bd)*1.15;col+=RIMC*(ggx(n,v,rl,.42,.04))*sr*(1.-.8*bd);
   float fr=pow(1.-max(dot(n,v),0.),4.);col+=SKYC*fr*.28*A*(1.-bd);
  }else if(m<2.5){vec3 q=p;q.x+=.012*sin(p.y*2.4+.6);float sg=sign(q.x);vec3 c=vec3(EYE.x*sg,EYE.yz),e=normalize(q-c);
   vec3 g=normalize(vec3(uGaze.x-sg*.02,uGaze.y,1.));vec3 X=normalize(cross(vec3(0,1,0),g)),Y=cross(g,X);vec2 i=vec2(dot(e,X),dot(e,Y));float r=length(i)*.136;if(dot(e,g)<0.)r=1.;
   float a=atan(i.y,i.x),ri=.061,fib=vn(vec3(a*9.,r*40.,sg))*.5+.5*vn(vec3(cos(a)*21.,sin(a)*21.,r*30.));
   vec3 iris=mix(${V3(LOOK.iris[0])},${V3(LOOK.iris[1])},smoothstep(.2,.8,fib));iris=mix(iris,vec3(.36,.25,.12),smoothstep(.034,.022,r)*.7);iris*=mix(1.,.16,smoothstep(.048,.061,r));iris*=smoothstep(.016,.021,r);
   // light gathers on the side opposite to the lamp
   vec3 lh=l*uHead;iris*=.75+1.1*smoothstep(-.05,.06,-dot(i*.136,normalize(vec2(dot(lh,X),dot(lh,Y)))));
   vec3 sc=vec3(.47,.41,.37);sc=mix(sc,vec3(.5,.17,.13),.55*smoothstep(.05,.14,abs(i.x)*.136)*(.4+.6*smoothstep(.05,.0,abs(vn(e*26.+3.*vn(e*11.))-.5))));
   vec3 al=mix(iris,sc,smoothstep(.058,.065,r));al=mix(al,vec3(.55,.2,.16),smoothstep(-.1,-.128,(q.x-c.x)*sg));vec2 ld=lids((q.x-c.x)*sg);float y=q.y-c.y;float lidsh=smoothstep(-.008,.05,ld.x-y)*smoothstep(-.006,.014,y-ld.y);
   vec3 ew=uHead*e;float el=dot(ew,l);col=al*(KEYC*max((el+.25)/1.25,0.)*mix(.25,1.,sh)*.62+amb*1.1+.05)*mix(.22,1.,lidsh);
   vec3 nc=normalize(e+g*smoothstep(.07,.03,r)*-.0+ (r<.066?(e-g)*.55:vec3(0)));nc=uHead*nc;vec3 rf=reflect(rd,nc);
   float gl=smoothstep(.972,.984,dot(rf,normalize(l+vec3(.0,.12,.1))));col+=vec3(5.,4.4,3.7)*gl*mix(.5,1.,lidsh);col+=SKYC*.5*smoothstep(-.1,.8,rf.y)*(.05+.5*pow(1.-max(dot(nc,v),0.),4.))*lidsh;col+=RIMC*.25*smoothstep(.9,.97,dot(rf,normalize(vec3(.75,.35,.5))))*lidsh;
   col+=vec3(.5,.42,.36)*smoothstep(.007,.0,abs(y-ld.y-.004))*.35;
  }else{vec3 al;float rg=.85,sp=.02;vec3 u=unsway(w);
   if(m<3.5){al=${V3(LOOK.hat)}*(.75+.6*fbm(p*14.));float a=ribA(p);al*=mix(.45,1.1,abs(cos(a*.5)));vec2 g=badge(p);if(p.z>0.&&abs(g.x)<.158&&abs(g.y)<.138){al=vec3(.2,.095,.04)*(.7+.6*fbm(p*22.));rg=.5;g*=1.25;
     float an=min(abs(length(g-vec2(0,.085))-.02),max(abs(g.x),abs(g.y)-.066));an=min(an,max(abs(g.y-.04),abs(g.x)-.045));an=min(an,max(abs(length(g-vec2(0,.005))-.085),g.y+.01));an=min(an,max(abs(abs(g.x)-.083+.4*abs(g.y+.012)),abs(g.y+.012)-.026));al=mix(al,vec3(.75,.66,.48),smoothstep(.014,.008,an));}}
   else if(m<4.5){al=vec3(.56,.49,.385)*(.75+.4*fbm(u*9.));al*=mix(.6,1.05,abs(cos(atan(u.x,u.z+.16)*31.)));}
   else if(m>5.5&&m<6.5){vec3 u=unsway(w);vec3 q=u.x<0.?inR(u):inL(u);float f=fbm(q*6.);al=mix(${V3(LOOK.skin[0])},${V3(LOOK.skin[1])},f);al=mix(al,vec3(.47,.17,.125),.5*smoothstep(.75,1.15,q.y)*smoothstep(-.3,.2,q.z+.1)+.25*smoothstep(.12,.0,abs(q.y-.92))*step(q.z,0.));
     al*=1.-.13*smoothstep(.5,.8,vn(RT*q*9.+2.5*vn(q*14.)))*step(q.z,0.);rg=.46;sp=.035;gL=u.x<0.?0.:1.;hand(q,u.x<0.?uCurlR:uCurlL);if(gN<.004){al=vec3(.6,.4,.33);rg=.22;sp=.05;}if(gR<.004){al=vec3(.75,.45,.13);rg=.2;sp=.7;}}
   else if(m>6.5&&m<7.5){al=vec3(.04,.045,.055)*(.7+.6*fbm(w*8.));rg=.9;}
   else if(m>7.5&&m<8.5){al=${V3(LOOK.boots)}*(.8+.5*fbm(w*4.));al=mix(al,vec3(.2,.17,.12),smoothstep(.22,.2,w.y-GROUND)*.6);rg=.28;sp=.045;}
   else if(m>10.5){al=vec3(.6,.36,.1);rg=.2;sp=.7;}
   else if(m>9.5){al=vec3(.6,.53,.41)*(.85+.25*fbm(p*20.))*mix(.5,1.,smoothstep(.0,.14,abs(cos(p.x*50.))))*mix(.35,1.,smoothstep(.2,.06,abs(p.x)));rg=.25;sp=.045;}
   else if(m>8.5){float rp=smoothstep(.84,.9,length((w-vec3(5.6,0,-3.2)).xz));al=mix(mix(vec3(.05,.04,.033),vec3(.16,.13,.1),fbm(w*vec3(6.,.8,6.))),vec3(.4,.33,.22)*(.6+.5*step(.5,fract(w.y*2.+atan(w.x-5.6,w.z+3.2)*5.))),rp);al=mix(al,vec3(.55,.6,.68),smoothstep(.6,.9,n.y));}
   else{al=${V3(LOOK.coat)}*(.6+.6*fbm(u*3.));float dt=smoothstep(.45,.75,fbm(u*1.3+5.))*.45+.5*smoothstep(-9.8,-11.2,w.y)*fbm(w*5.);al=mix(al,${V3(LOOK.coat)}*.38+vec3(.012,.01,.008),dt*.6);rg=.36+.2*dt;
     vec3 cq=vec3(u.x-.06,mod(u.y+.35,1.45)-.725,u.z);float tor=step(abs(u.x),1.75)*step(0.,u.z);
     if(u.y<-2.9&&u.y>-9.6&&tor>.5&&length(cq.xy)<.137){al=mix(vec3(.05,.025,.014),vec3(.17,.09,.045),fbm(vec3(cq.xy*14.,u.y)));al*=1.-.8*smoothstep(.024,.016,length(abs(cq.xy)-.032));rg=.25;sp=.05;}
     else if(tor>.5){float fl=4.35+.16*cos(abs(u.x)*1.7)-.05*sin(abs(u.x)*9.+u.z*3.);float st=min(abs(abs(u.x-.06)-.2),9.);float dash=step(.38,fract(u.y*6.5));float a1=smoothstep(.02,.009,st)*dash*step(u.y,-2.6);
       dash=step(.38,fract(u.x*6.5));a1=max(a1,smoothstep(.02,.009,min(abs(u.y+fl-.1),min(abs(u.y+10.9),abs(u.y+10.8))))*dash);vec2 k=abs(vec2(abs(u.x)-1.02,u.y+8.15))-vec2(.43,.65);float pk=abs(max(k.x,k.y));a1=max(a1,smoothstep(.02,.009,pk)*step(.38,fract((u.x+u.y)*6.5))*step(u.y,-7.8));al=mix(al,vec3(.78,.7,.5),a1*.8);}
     if(u.y>-2.35&&u.y<-1.2&&length((u.xz-vec2(0,-.2))/vec2(1.,.95))<.95+.22*(u.y+2.)-.005){al=vec3(.16,.085,.045)*(.6+.6*abs(sin(atan(u.x,u.z+.2)*46.)));rg=.9;sp=.01;}sp=.04;}
   if(m<3.5||(m>4.5&&m<5.5)||(m>7.5&&m<8.5)){float ar;vec3 cp=cloth(w,m,ar),nl2=nrm(w,2.,.06);if(ar>.5)nl2.y=.35;if(m<3.5)nl2.y=(nl2*uHead).y;vec2 c=wor(cp*13.);float big=fbm(cp*2.6+2.);float up=smoothstep(.05,.8,nl2.y);float fk=smoothstep(.36,.22,c.x+.25*vn(cp*60.)-.12)*step(.62-.4*up,vn(cp*4.7))*smoothstep(-.1,.4,nl2.y+.25*(big-.3))*(m<3.5&&p.z>0.&&abs(badge(p).x)<.17&&abs(badge(p).y)<.15?0.:1.);
     float pile=smoothstep(.62,.78,nl2.y*.75+.5*(big-.35)+.12*vn(cp*30.)-(m<3.5?.12:0.)-ar);fk=clamp(fk*.85+pile,0.,1.)*(m>4.5&&u.y<-2.3&&u.y>-11.5?.65:1.);al=mix(al,vec3(.72,.78,.86),fk);rg=mix(rg,.8,fk);}
   // the beard throws its shadow on the wool
   float bs=m>3.5&&w.y>-3.5?mix(1.,.28,smoothstep(.62,.2,length((w.xy-fromHead(vec3(0,-1.25,.6)).xy)*vec2(.85,.8)))):1.;
   col=al*(KEYC*max((nl+.12)/1.12,0.)*sh*bs*.85+RIMC*max((nr+.2)/1.2,0.)*sr*.75+amb*mix(1.,bs,.6));
   col+=KEYC*ggx(n,v,l,rg,sp)*sh*bs+RIMC*ggx(n,v,rl,rg,sp)*sr;float fr=pow(1.-max(dot(n,v),0.),3.);if(m<4.5)col+=al*fr*1.2*(amb+RIMC*.2*sr);}
 }
 else{float tg=(GROUND-ro.y)/rd.y;vec3 w=ro+rd*tg;if(rd.y<0.&&w.z>-11.){gl_FragDepth=min(-rd.z*tg/90.,1.);float gap;vec3 al=wood(w,gap),n=vec3(0,1,0);float bx=length(w.xz-vec2(1.5,-1.))<14.?1.:0.;
   float sh=bx>.5?shadowL(w+n*.03,uKey,7.):1.,A=bx>.5?clamp(ao(w,n)*.6+.4*clamp(mapw(w+vec3(0,.5,0)).x/.5,0.,1.),0.,1.):1.;
   float wet=smoothstep(.45,.6,fbm(vec3(w.xz*.35,8.)));vec3 nn=normalize(n+.12*(vec3(vn(w*vec3(6,1,2)),.5,vn(w*vec3(6,1,2)+9.))-.5));float fr=.03+.6*pow(1.-max(dot(nn,-rd),0.),5.);
   col=al*(KEYC*uKey.y*sh*.8+SKYC*A*1.1)+gap*(KEYC*ggx(nn,-rd,uKey,.3,.04)*sh+vec3(.4,.4,.42)*fr*A)*wet;col*=mix(1.,.55,smoothstep(-9.,-11.,w.z)*0.+step(w.z,-10.4));}}
 o=vec4(col,hit?1.:0.);}`;
const POST = `#version 300 es
precision highp float;uniform sampler2D uS;uniform vec2 uRes;uniform float uT;uniform int uK;uniform float uZ;uniform vec4 uP[4];out vec4 o;
float h(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float vnn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
vec3 tm(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
void main(){ivec2 b=ivec2(gl_FragCoord.xy)*uK;vec3 c=vec3(0);for(int y=0;y<uK;y++)for(int x=0;x<uK;x++){vec3 s=min(texelFetch(uS,b+ivec2(x,y),0).rgb,vec3(6.));c+=s/(1.+dot(s,vec3(.3)));}c/=float(uK*uK);c/=max(1.-dot(c,vec3(.3)),.05);
 vec2 uv=gl_FragCoord.xy/uRes;vec3 g=vec3(0);float W=0.;for(int i=0;i<40;i++){float a=float(i)*2.4,r=sqrt(float(i)+.5)*.0085;vec3 s=textureLod(uS,uv+vec2(cos(a),sin(a)*1.78)*r,3.).rgb;g+=max(s-.75,0.);W+=1.;}c+=g/W*.22;
 vec2 q=uv*2.-1.;
 for(int L=0;L<3;L++){float f=float(L),sc=(7.+f*6.)*uZ;vec2 s=vec2(q.x*1.78,q.y)*sc*.5+vec2(-uT*(1.6-.3*f),uT*(1.9-.25*f));s.x+=.4*sin(s.y*.6+f);vec2 id=floor(s);float r=h(id+f*37.);vec2 pp=fract(s)-.5-(vec2(h(id+3.),h(id+8.))-.5)*.45;if(r>.88)c+=vec3(.75,.8,.88)*smoothstep(.1+.03*(2.-f),.0,length(pp*mat2(.8,.6,-.6,.8)*vec2(1.,.55)))*(.1+.08*f);}
 for(int i=0;i<4;i++){vec4 P=uP[i];if(P.w<.002)continue;vec2 d=(vec2(q.x*1.7778,q.y)-P.xy)/P.z;float L=length(d*vec2(.8,1.));if(L<1.6){vec2 s=d*2.1+vec2(float(i)*7.+P.z*2.,P.w*3.);float f=vnn(s)*.55+vnn(s*2.1+3.)*.28+vnn(s*4.3+8.)*.17;float a=P.w*smoothstep(1.25,.1,L+.9*(f-.5))*smoothstep(.22,.75,f);c=mix(c,vec3(.95,.86,.78),a);}}
 c*=1.-.28*dot(q*vec2(.8,.7),q*vec2(.8,.7));c=tm(c*.92);c=pow(c,vec3(1./2.2));c=mix(c,c*c*(3.-2.*c),.22);c+=(h(gl_FragCoord.xy+fract(uT)*513.)-.5)*.022;o=vec4(c,1);}`;
