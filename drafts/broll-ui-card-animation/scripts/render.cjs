const fs=require('fs'),path=require('path');
const {bundle}=require('@remotion/bundler');
const {getCompositions,renderMedia,renderStill}=require('@remotion/renderer');
const ROWS=[{id:'IconDrop',file:'v8_M6_图标掉落_教材Skill.mov',stills:[20,50,72,83]},{id:'UiCards',file:'v8_M7_UI卡片_方案报告.mov',stills:[12,45,70,82,100]}];
(async()=>{
 const serveUrl=await bundle({entryPoint:path.join(__dirname,'src/index.tsx'),publicDir:path.join(__dirname,'public')});
 const opts={gl:'angle'};const comps=await getCompositions(serveUrl,{chromiumOptions:opts});
 for(const row of ROWS){const composition=comps.find(c=>c.id===row.id);
  for(const fr of row.stills)await renderStill({serveUrl,composition,output:path.join(__dirname,'qa',`${row.id}_${fr}.png`),frame:fr,chromiumOptions:opts,imageFormat:'png'});
  console.log('QA',row.id);if(process.argv.includes('--stills'))continue;
  const out=path.join(__dirname,'out',row.file);
  await renderMedia({serveUrl,composition,outputLocation:out,codec:'prores',pixelFormat:'yuva444p10le',proResProfile:'4444',imageFormat:'png',chromiumOptions:opts,concurrency:2});
  console.log('RENDERED',row.id,fs.statSync(out).size);}
})().catch(e=>{console.error(e);process.exit(1)});