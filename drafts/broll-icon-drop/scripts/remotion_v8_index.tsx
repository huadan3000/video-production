import React from 'react';
import {AbsoluteFill,Composition,registerRoot,useCurrentFrame,interpolate} from 'remotion';
// v8 模块6 图标掉落入场 + 模块7 UI/卡片动画。帧号与口播字时间一一对应（见 ../design_v8.json）。
const clamp={extrapolateLeft:'clamp' as const,extrapolateRight:'clamp' as const};
const ramp=(f:number,a:number,b:number)=>interpolate(f,[a,b],[0,1],clamp);
const easeOut=(x:number)=>1-Math.pow(1-x,3);
const FONT='"Microsoft YaHei","PingFang SC","Noto Sans SC",sans-serif';
// 掉落：10 帧自由落体 + 5 帧回弹落定 = 15 帧；落地帧 = start+10
const drop=(f:number,s:number)=>{const p=f-s;if(p<0)return {y:-1400,sy:1,o:0};
 if(p<10){const u=p/10;return {y:-320*(1-u*u),sy:1+0.06*u,o:ramp(p,0,3)}}
 if(p<15){const u=(p-10)/5;return {y:-30*Math.sin(Math.PI*u)*(1-u*.4),sy:[.84,.95,1.05,1.02,1][Math.floor(p-10)],o:1}}
 return {y:0,sy:1,o:1}};
const Glyph=({k,c}:{k:string,c:string})=>{const s={fill:'none',stroke:c,strokeWidth:9,strokeLinecap:'round' as const,strokeLinejoin:'round' as const};
 if(k==='book')return <g {...s}><path d="M-52-34q26-12 52 2q26-14 52-2v70q-26-12-52 2q-26-14-52-2z"/><path d="M0-32v70"/></g>;
 if(k==='play')return <g {...s}><rect x="-56" y="-40" width="112" height="80" rx="14"/><path d="M-12-18 22 0-12 18z" fill={c}/></g>;
 if(k==='doc')return <g {...s}><path d="M-38-52h50l26 26v78h-76z"/><path d="M12-52v26h26M-22 0h44M-22 22h30"/></g>;
 if(k==='cap')return <g {...s}><path d="M-62-10 0-38 62-10 0 18z"/><path d="M-34 4v26q34 22 68 0V4M56-6v34"/></g>;
 if(k==='bolt')return <g {...s}><path d="M8-54-30 6h30l-8 48 38-60H0z" fill={c}/></g>;
 if(k==='puzzle')return <g {...s}><path d="M-44-44h28a14 14 0 1 1 28 0h32v32a14 14 0 1 0 0 28v28h-32a14 14 0 1 0-28 0h-28z"/></g>;
 if(k==='gear')return <g {...s}><circle r="20"/><path d="M0-52v16M0 36v16M-52 0h16M36 0h16M-37-37l11 11M26 26l11 11M37-37 26-26M-26 26l-11 11"/></g>;
 return <g {...s}><path d="M-46-30h92M-46 0h92M-46 30h60"/><circle cx="40" cy="30" r="9" fill={c}/></g>};
const ICONS=[
 {x:190,y:610,k:'book',l:'教程',s:15},{x:430,y:610,k:'play',l:'网课',s:22},{x:650,y:610,k:'doc',l:'电子书',s:29},{x:890,y:610,k:'cap',l:'教材',s:36},
 {x:190,y:930,k:'bolt',l:'Skill',s:38,g:1},{x:430,y:930,k:'puzzle',l:'Skill',s:44,g:1},{x:650,y:930,k:'gear',l:'Skill',s:50,g:1},{x:890,y:930,k:'list',l:'Skill',s:56,g:1}];
const IconDrop=()=>{const f=useCurrentFrame();
 return <AbsoluteFill style={{background:'radial-gradient(ellipse at 50% 42%, #EDE5DC 0%, #E5DBD2 45%, #CAC0B3 100%)'}}>
  <svg width={1080} height={1920}>
   <ellipse cx="540" cy="1080" rx="520" ry="40" fill="#2A231C" opacity=".07"/>
   {ICONS.map((it,i)=>{const d=drop(f,it.s);const chk=ramp(f,62+i*2,66+i*2);const size=196;
    return <g key={i} opacity={d.o} transform={`translate(${it.x} ${it.y})`}>
     <ellipse cx="0" cy={size/2+14} rx={70*(1-Math.min(1,-d.y/320)*.6)} ry="12" fill="#2A231C" opacity={.18*d.o}/>
     <g transform={`translate(0 ${d.y}) scale(${1/Math.sqrt(d.sy)} ${d.sy})`} style={{transformOrigin:`0px ${size/2}px`}}>
      <rect x={-size/2} y={-size/2} width={size} height={size} rx={size*.22} fill="#2A231C"/>
      <Glyph k={it.k} c={it.g?'#F6C323':'#F3EDE6'}/>
      <text x="0" y={size/2+62} textAnchor="middle" fontFamily={FONT} fontWeight={700} fontSize={36} fill="#2A231C">{it.l}</text>
      <g opacity={chk} transform={`translate(${size/2-10} ${-size/2+10}) scale(${.6+.4*easeOut(chk)})`}><circle r="26" fill="#EE6547"/><path d="m-11 1 8 8 15-16" fill="none" stroke="#fff" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round"/></g>
     </g></g>})}
  </svg></AbsoluteFill>};
// UI 卡片：t0 = 25.000s（你问它一个方案怎么写）
const PROMPT='帮我写一个方案';
const UiCards=()=>{const f=useCurrentFrame();
 const typed=PROMPT.slice(0,Math.max(0,Math.min(PROMPT.length,Math.floor((f-2)*20/30))));
 const press=f>=26&&f<30?.9:1;const sent=ramp(f,27,33);
 const cards=[0,1,2,3,4].map(i=>38+i*6);
 const cp=f>=80&&f<84?.9:1;const fly=easeOut(ramp(f,86,100));const toast=ramp(f,88,94);
 return <AbsoluteFill style={{background:'radial-gradient(ellipse at 50% 40%, #121510 0%, #040603 75%)',fontFamily:FONT}}>
  <div style={{position:'absolute',left:80,top:330,width:920,height:860,borderRadius:32,background:'#1A1A1A',boxShadow:'0 30px 80px rgba(0,0,0,.6)',overflow:'hidden'}}>
   <div style={{height:92,display:'flex',alignItems:'center',padding:'0 36px',borderBottom:'2px solid #262626',color:'#cfcfcf',fontSize:34,fontWeight:700}}><span style={{width:18,height:18,borderRadius:9,background:'#5BC27A',marginRight:16}}/>AI 助手</div>
   {sent>0&&<div style={{position:'absolute',right:36,top:130+60*(1-sent),opacity:sent,background:'#EE6547',color:'#fff',fontSize:40,fontWeight:700,padding:'18px 30px',borderRadius:'26px 26px 6px 26px'}}>{PROMPT}</div>}
   {cards.map((s,i)=>{const p=easeOut(ramp(f,s,s+8));if(f<s)return null;const lift=i*-14;
    return <div key={i} style={{position:'absolute',left:60+i*10+fly*(700+i*60),top:240+i*74+(1-p)*260+lift-fly*(500+i*40),width:640,height:230,borderRadius:16,background:'#E9E0CB',opacity:p*(1-fly*.2),transform:`rotate(${(i%2?1.6:-1.8)*(1-p)+(i-2)*.8+fly*14}deg)`,boxShadow:'0 14px 34px rgba(0,0,0,.45)',padding:'28px 34px',boxSizing:'border-box'}}>
     <div style={{fontSize:36,fontWeight:800,color:'#2A231C'}}>方案报告 {String.fromCharCode(65+i)}</div>
     {[0,1,2].map(j=><div key={j} style={{height:16,borderRadius:8,background:'#2A231C',opacity:.16,margin:'22px 0 0',width:`${[92,78,86,58][j]}%`}}/>)}
     {i===4&&<div style={{position:'absolute',right:28,top:24,background:'#C45E38',color:'#fff',fontSize:30,fontWeight:800,padding:'10px 22px',borderRadius:12,transform:`scale(${cp})`}}>复制</div>}
    </div>})}
   <div style={{position:'absolute',left:30,right:30,bottom:30,height:104,borderRadius:22,background:'#262626',display:'flex',alignItems:'center',padding:'0 30px',color:'#f2f2f2',fontSize:40}}>
    <span style={{opacity:sent>0?0:1}}>{sent>0?'':typed}</span>{f<27&&f%16<9&&<span style={{width:4,height:46,background:'#f2f2f2',marginLeft:4}}/>}
    <div style={{marginLeft:'auto',width:70,height:70,borderRadius:35,background:'#EE6547',transform:`scale(${press})`,display:'flex',alignItems:'center',justifyContent:'center'}}><svg width="34" height="34" viewBox="-17 -17 34 34"><path d="M0 12V-12M-10-2 0-12 10-2" stroke="#fff" strokeWidth="5" fill="none" strokeLinecap="round" strokeLinejoin="round"/></svg></div>
   </div>
   {toast>0&&<div style={{position:'absolute',left:'50%',top:420,transform:`translateX(-50%) scale(${.8+.2*toast})`,opacity:toast,background:'#F3EDE6',color:'#2A231C',fontSize:38,fontWeight:800,padding:'16px 34px',borderRadius:40}}>✓ 已复制，拿去用</div>}
  </div></AbsoluteFill>};
const Root=()=><>
 <Composition id="IconDrop" component={IconDrop} durationInFrames={84} fps={30} width={1080} height={1920}/>
 <Composition id="UiCards" component={UiCards} durationInFrames={110} fps={30} width={1080} height={1920}/>
</>;
registerRoot(Root);