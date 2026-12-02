import React from 'react';
import {AbsoluteFill, Easing, Img, staticFile, useCurrentFrame} from 'remotion';
import c from './scene.json';

export const TOTAL = Math.round(c.seconds * c.fps);
const clamp = (x: number) => Math.max(0, Math.min(1, x));
const mix = (a: number, b: number, p: number) => a + (b-a)*p;
const ease = Easing.bezier(.33, 0, .15, 1);

export const PageFocus: React.FC<{mark?: boolean; shade?: boolean}> = ({mark=true, shade=true}) => {
  const f = useCurrentFrame() / TOTAL * 240;
  const ramp = (a: number, b: number) => clamp((f-a)/(b-a));
  const p = ease(ramp(18,78));
  const follow = Easing.inOut(Easing.cubic)(ramp(120,166));
  const {sourceWidth: sw, sourceHeight: sh, width: w, height: h, target: b} = c;
  const bx=b.x+b.width/2, by=b.y+b.height/2;
  const start = .88 * Math.min(w/sw,h/sh);
  const end = Math.max(start, Math.min(start*c.zoomMultiplier,w*.70/b.width,h*.35/b.height));
  const z=mix(start,end,p);
  const cx=mix(sw/2,bx-sw*.021,p)+follow*sw*.0065;
  const cy=mix(sh/2,by+sh*.045,p)-follow*sh*.0052;
  const side=c.nearSide==='right'?-1:c.nearSide==='left'?1:0;
  const ry=side*(c.angle*p-6*follow), rx=6*p-2*follow, rz=side*(2*p-.6*follow);
  const dim=shade?c.dimOpacity*ease(ramp(69,89)):0;
  const draw=1-Math.pow(1-ramp(87,101),2.2);
  const arrow=1-Math.pow(1-ramp(106,117),2.2);
  const x=b.x-6,y=b.y-5,rw=b.width+12,rh=b.height+10;
  const circle=`M ${x+rw*.97} ${y+rh*.38} C ${x+rw*.94} ${y-rh*.02},${x+rw*.65} ${y-rh*.03},${x+rw*.49} ${y}
    C ${x+rw*.18} ${y},${x-rw*.02} ${y+rh*.12},${x} ${y+rh*.5}
    C ${x-rw*.02} ${y+rh*.92},${x+rw*.2} ${y+rh*1.02},${x+rw*.5} ${y+rh}
    C ${x+rw*.8} ${y+rh},${x+rw*1.01} ${y+rh*.88},${x+rw} ${y+rh*.52}
    C ${x+rw} ${y+rh*.28},${x+rw*.96} ${y+rh*.12},${x+rw*.90} ${y+rh*.12}`;
  const below=sh-(b.y+b.height)>70;
  const ax=b.x+b.width*.78, ay=below?y+rh+7:y-7, dir=below?1:-1;
  const arrowPath=`M ${ax+22} ${ay+dir*49} Q ${ax+17} ${ay+dir*18},${ax} ${ay} M ${ax} ${ay} L ${ax+1} ${ay+dir*13} M ${ax} ${ay} L ${ax+13} ${ay+dir*2}`;
  const stroke=Math.max(1.5,Math.min(sw,sh)*.0047);
  return <AbsoluteFill style={{background:c.background,overflow:'hidden'}}>
    <div style={{position:'absolute',inset:0,perspective:`${w*2.037}px`,perspectiveOrigin:`${w/2}px ${h/2}px`}}>
      <div style={{position:'absolute',width:sw,height:sh,zoom:z,
        transform:`translate(${w/2/z-cx}px,${h/2/z-cy}px) rotateY(${ry}deg) rotateX(${rx}deg) rotateZ(${rz}deg)`,
        transformOrigin:`${cx}px ${cy}px`,transformStyle:'preserve-3d',borderRadius:20,boxShadow:'0 30px 75px #30251b38'}}>
        <Img src={staticFile(c.image)} style={{position:'absolute',inset:0,width:sw,height:sh,borderRadius:20}}/>
        <svg width={sw} height={sh} viewBox={`0 0 ${sw} ${sh}`} style={{position:'absolute',inset:0,overflow:'visible'}}>
          <defs><mask id="page-focus-hole"><rect width={sw} height={sh} fill="white"/>
            <rect x={b.x} y={b.y} width={b.width} height={b.height} rx={Math.min(15,b.height/4)} fill="black"/>
          </mask></defs>
          <rect width={sw} height={sh} rx={20} fill="#352b21" opacity={dim} mask="url(#page-focus-hole)"/>
          {mark&&draw>0&&<>
            <path d={circle} fill="none" stroke={c.markColor} strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1-draw}/>
            {c.arrow&&<path d={arrowPath} fill="none" stroke={c.markColor} strokeWidth={stroke*.88} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1-arrow}/>}
          </>}
        </svg>
      </div>
    </div>
  </AbsoluteFill>;
};
