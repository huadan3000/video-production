import {PageFocus,TOTAL} from './Focus';
import c from './scene.json';
export const WORKBENCH={name:c.label,fps:c.fps,width:c.width,height:c.height,total:TOTAL,background:c.background,
 shots:[{id:'focus',label:c.label,from:0,duration:TOTAL,component:PageFocus,props:{mark:true,shade:true},
 schema:[{type:'boolean',key:'mark',label:'显示圈选',default:true},{type:'boolean',key:'shade',label:'压暗周围',default:true}]}],
 transitions:[],captions:[],overlays:[],sfx:[],bgm:[],original:PageFocus};
