// What he does: everything is a function of time. He looks out, turns to us, the camera backs away, he waves.
const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),sm=u=>(u=cl(u),u*u*u*(u*(u*6-15)+10)),ramp=(t,a,b)=>sm((t-a)/(b-a)),mx=(a,b,u)=>a+(b-a)*u;
const keys=(t,K)=>{let v=K[0][1];for(let i=1;i<K.length;i++)v+=(K[i][1]-K[i-1][1])*ramp(t,K[i-1][2]??K[i-1][0],K[i][0]);return v;};
const blinkAt=(t,c)=>{const u=t-c;return u<0?sm((u+.09)/.09):1-sm(u/.2);};
const V={n:v=>{const l=Math.hypot(...v);return v.map(x=>x/l);},x:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],l:(a,b,u)=>a.map((x,i)=>mx(x,b[i],u)),d:(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0)};
const turn=(a,b,u)=>{a=V.n(a);b=V.n(b);const w=Math.acos(cl(V.d(a,b),-1,1));return w<1e-3?b:a.map((x,i)=>(Math.sin((1-u)*w)*x+Math.sin(u*w)*b[i])/Math.sin(w));};
// an arm is posed by its joints: direction of the upper arm, of the forearm, where the palm looks
const REST={u:[-.17,-1,-.06],f:[-.02,-1,.3],h:[.04,-1,.12],p:[1,.05,-.25],c:.5},MID={u:[-.42,-.9,.22],f:[-.1,.12,1],h:[-.1,.2,1],p:[.95,-.1,.25],c:.3},UP={u:[-.8,-.5,.3],f:[-.2,1,.3],h:[-.08,1,.06],p:[.05,-.05,1],c:.06};
const arm=(u,wav,lag,drop)=>{const a=u<.5?REST:MID,b=u<.5?MID:UP,k=u<.5?u*2:u*2-1,S=[-1.82,-2.85+.22*sm(u)+drop,-.35];
  const U=turn(a.u,b.u,k);let F=turn(a.f,b.f,k),Hd=turn(a.h,b.h,k);const r=(v,g)=>[v[0]*Math.cos(g)-v[1]*Math.sin(g),v[0]*Math.sin(g)+v[1]*Math.cos(g),v[2]];F=r(F,wav);Hd=r(Hd,wav+lag);
  const E=S.map((x,i)=>x+U[i]*2.95),W=E.map((x,i)=>x+F[i]*2.6);let P=turn(a.p,b.p,k);const d=V.d(P,Hd);P=V.n(P.map((x,i)=>x-d*Hd[i]));const X=V.x(Hd,P);return{S,E,W,H:[...X,...Hd,...P],curl:mx(a.c,b.c,k)};};
// THE STORY: change the seconds here. Each beat is stretched or shortened as a whole: stay within 0.7 to 1.6 times the length given on the right.
const BEATS=[
  ["alone",1.8],       // 1.8  eyes on the sea, heavy lids
  ["notices",1.5],     // 1.5  the eyes leave first, then the head; surprise
  ["smiles",1.2],      // 1.2  he knows us
  ["laughs",2.1],      // 2.1  eyes closed, teeth, shoulders
  ["backs away",1.6],  // 1.6  the camera goes from the face to the waist
  ["waves",3.2],       // 3.2
  ["wide",3.6],        // 3.6  the arm comes down, the camera shows the whole body
];
const END="sea";       // "sea": he turns back to it; "us": he keeps smiling at us
const OWN=[1.8,1.5,1.2,2.1,1.6,3.2,3.6],DUR=BEATS.reduce((s,b)=>s+b[1],0),SEA=END==="sea"?1:0;
const story=t=>{let a=0,o=0;for(let i=0;i<OWN.length;i++){const d=BEATS[i][1];if(t<=a+d||i===OWN.length-1)return o+(t-a)*OWN[i]/d;a+=d;o+=OWN[i];}};
// when he breathes out (in the seconds of the original story), and how strongly
const BREATH=[[.35,.3],[2.7,.34],[4.75,.16],[5.02,.16],[5.35,.2],[6.7,.24],[8.9,.3],[11.4,.28],[13.6,.3]];
// The story: alone with the sea — he notices us — surprise — he knows us — he laughs — he waves — back to the sea, less sad.
const act=t=>moment(story(t));
const moment=(t)=>{
  const bump=(a,b,c,d)=>ramp(t,a,b)*(1-ramp(t,c,d));
  const laugh=bump(4.55,4.95,5.7,6.5),ha=laugh*Math.sin((t-4.6)*2*Math.PI*3.7);
  const yaw=keys(t,[[0,.62,1.75],[2.75,-.02,12.6],[14.2,-.02+.52*SEA]]),pitch=keys(t,[[0,.03,1.75],[2.5,-.03,3.2],[4,.0,4.5],[5.05,-.13,5.5],[6.5,.05,8],[9,-.02,12.6],[14.2,-.03]])+.012*ha,roll=keys(t,[[0,.03,1.8],[2.7,0,3.2],[4.2,-.085,5.6],[6.6,-.05,8],[9,.07,11],[12.4,0]]);
  const eyeW=keys(t,[[0,.6,1.4],[1.62,-.06,12.2],[12.45,-.06+.66*SEA]]);
  const b=Math.max(.16*(1-ramp(t,1.3,1.6)),...[.75,1.72,3.35,6.75,8.3,10.4,12.35,14.1].map(c=>blinkAt(t,c)),.62*laugh);
  const surprise=bump(2.05,2.4,3,3.7),warm=ramp(t,3.3,4.2),smile=cl(warm*.9+.2*laugh)*(1-.6*SEA*ramp(t,12.4,14.2));
  const sad=mx(.95,.12,ramp(t,1.9,2.4))+.16*bump(3.3,4.2,4.5,5)+.2*bump(6.3,7,8.2,9)+.45*SEA*ramp(t,12.8,14.2);
  const open=cl(.3*surprise+(.6)*warm*(1-SEA*ramp(t,12,13.2))+laugh*(.42+.16*ha/Math.max(laugh,.01)));
  const br=Math.sin(t*1.55),p1=ramp(t,6.6,8.5),p2=ramp(t,11,13.4);
  const up=ramp(t,8.2,9.3)*(1-ramp(t,11,12.4)),on=ramp(t,8.95,9.45)*(1-ramp(t,10.7,11.3)),ph=(t-9.1)*8.2;
  const sway=keys(t,[[0,0,6.5],[7.5,.1,8.1],[9.3,.3,11],[12.6,-.05]])+.03*Math.sin(t*.8),lift=.012*br+.018*ha-.02*laugh;
  const L=Math.log,D=Math.exp(mx(mx(L(9.1),L(21),p1),L(38),p2)),foc=mx(mx(5.9,5.3,p1),3.55,p2);
  return{yaw:yaw+.01*Math.sin(t*.9),pitch:pitch+.007*Math.sin(t*1.3+1),roll,gx:cl(eyeW-yaw,-.45,.45)+.01*Math.sin(Math.floor(t*2.3)*7),gy:(1-SEA*ramp(t,12.2,12.5))*mx(mx(-.03,-.1,p1),-.17,p2)+pitch*.85+.008*Math.sin(Math.floor(t*1.7)*5),blink:cl(b),smile,brow:.95*surprise+.3*warm*(1-p2)+.25*laugh,lid:1.1*surprise,frown:.3*(1-ramp(t,1.7,2.1)),sad:cl(sad),open,squint:.1+.8*smile+.2*laugh,
    shift:[sway,lift,.006*br-.05*laugh],sway,twist:keys(t,[[0,.16,1.8],[3.2,0,8.1],[9.4,-.14,11],[12.6,.06]]),wide:ramp(D,11,30),cam:[mx(mx(.02,-1.0,p1),.5,p2),mx(mx(-.3,-2.35,p1),-7.45,p2),D],foc,
    R:arm(up,.2*on*Math.sin(ph),.16*on*Math.sin(ph-.9),lift),L:(()=>{const g=.02*Math.sin(t*.8-.6)+.05*(ramp(t,8.3,9.3)-ramp(t,11.1,12.4));return arm(.04+.02*Math.sin(t*.8-1),-g,-g*.6,lift);})()};
};
