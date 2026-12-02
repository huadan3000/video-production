import React from 'react';
import {AbsoluteFill,Easing,Img,staticFile,useCurrentFrame} from 'remotion';
export const TOTAL=240;
const C=(x:number)=>Math.max(0,Math.min(1,x));
const progress=(f:number,a:number,b:number)=>C((f-a)/(b-a));
const mix=(a:number,b:number,p:number)=>a+(b-a)*p;
const ease=Easing.bezier(.33,0,.15,1);
const INK='#b63022';
// All camera, SVG mask, circle, and arrow share the SAME page-space plane.
// Adapted from video-shotcraft/assets/lib/PageCam.tsx: CSS zoom layout rasterization + focal pivot.
export const PageFocus:React.FC<{mark?:boolean;shade?:boolean}>=({mark=true,shade=true})=>{
 const f=useCurrentFrame();
 const p=ease(progress(f,18,78));
 const follow=Easing.inOut(Easing.cubic)(progress(f,120,166));
 const z=mix(1.18,2.38,p),cx=mix(382,552,p)+follow*5,cy=mix(384,275,p)-follow*4;
 const ry=mix(0,-25,p)+follow*6,rx=mix(0,6,p)-follow*2,rz=mix(0,-2,p)+follow*.6;
 const dim=shade?.48*ease(progress(f,69,89)):0;
 const draw=1-Math.pow(1-progress(f,87,101),2.2);
 const arrow=1-Math.pow(1-progress(f,106,117),2.2);
 return <AbsoluteFill style={{background:'#f1e4cc',overflow:'hidden'}}>
  <AbsoluteFill style={{background:'radial-gradient(ellipse at 45% 38%,#fcf6e7 0%,#ecdbb9 74%,#dec49b 100%)'}}/>
  <div style={{position:'absolute',inset:0,perspective:'2200px',perspectiveOrigin:'540px 960px'}}>
   <div style={{position:'absolute',width:764,height:768,zoom:z,transform:`translate(${540/z-cx}px,${960/z-cy}px) rotateY(${ry}deg) rotateX(${rx}deg) rotateZ(${rz}deg)`,transformOrigin:`${cx}px ${cy}px`,transformStyle:'preserve-3d',borderRadius:30,boxShadow:'0 36px 85px #60421f38'}}>
    <Img src={staticFile('page.png')} style={{position:'absolute',inset:0,width:764,height:768,borderRadius:30}}/>
    <svg width={764} height={768} viewBox="0 0 764 768" style={{position:'absolute',inset:0,overflow:'visible'}}>
     <defs><mask id="focus-hole"><rect width="764" height="768" fill="white"/><rect x="438" y="210" width="268" height="57" rx="15" fill="black"/></mask></defs>
     <rect width={764} height={768} rx={30} fill="#352b21" opacity={dim} mask="url(#focus-hole)"/>
     {mark&&draw>0&&<>
      <path d="M 697 233 C 688 211, 625 208, 565 208 C 493 208, 437 213, 431 235 C 422 261, 477 272, 559 272 C 636 272, 700 266, 705 244 C 710 227, 693 219, 676 218" fill="none" stroke={INK} strokeWidth={3.6} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1-draw}/>
      <path d="M 677 320 Q 670 289, 651 278 M 650 278 L 651 292 M 650 278 L 664 280" fill="none" stroke={INK} strokeWidth={3.2} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1-arrow}/>
     </>}
    </svg>
   </div>
  </div>
 </AbsoluteFill>;
};
