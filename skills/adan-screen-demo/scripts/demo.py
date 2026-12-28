"""Render layered screen inserts. Coordinates are local to the original cropped pixels."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageColor
from functools import lru_cache
import json,math,subprocess,sys,av,imageio_ffmpeg,numpy as np
FF=imageio_ffmpeg.get_ffmpeg_exe()
def check(cond,msg):
 if not cond:raise ValueError(msg)
def ease(x):
 x=max(0,min(1,x))
 return x*x*(3-2*x)
def key(k,t):
 if isinstance(k[0],(float,int)):return k
 for a,b in zip(k,k[1:]):
  if t<=b[0]:
   q=ease((t-a[0])/(b[0]-a[0]))
   return [x+(y-x)*q for x,y in zip(a[1:],b[1:])]
 return k[-1][1:]
@lru_cache(90)
def font(n):return ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',n)
@lru_cache(80)
def masks(w,h,r):
 m=Image.new('L',(2*w,2*h));ImageDraw.Draw(m).rounded_rectangle((0,0,2*w-1,2*h-1),2*r,255)
 m=m.resize((w,h),Image.Resampling.LANCZOS)
 shade=Image.new('L',(w+128,h+128));shade.paste(53,(64,64,w+64,h+64),m)
 return m,shade.filter(ImageFilter.GaussianBlur(26))
class Layer:
 def __init__(self,s):
  self.s=s;self.reader=None;self.last=-1
  path=Path(s['source']);check(path.is_file(),str(path))
  if path.suffix.lower() in ('.png','.jpg','.jpeg','.webp'):
   self.im=Image.open(path).convert('RGB')
  else:
   self.reader=av.open(str(path));v=self.reader.streams.video[0];v.thread_type='AUTO'
   start=s.get('still',s.get('in',0))
   self.reader.seek(int(start*1e6));self.it=self.reader.decode(v)
   self.get(start)
   if 'still' in s:self.reader.close();self.reader=None
 def get(self,t):
  if self.reader and self.last<t-.0005:
   for f in self.it:
    if f.time>=t-.0005:
     self.last=f.time;self.im=f.to_image();break
   else:raise ValueError('视频长度不足')
  return self.im
 def draw(self,bg,t):
  s=self.s
  if not s['start']<=t<s['end']:return
  im=self.get(t-s['start']+s.get('in',0))
  x,y,w,h=key(s['crop'],t)
  check(x>=0 and y>=0 and x+w<=im.width+.001 and y+h<=im.height+.001,'源裁区越界')
  cx,cy,width,angle=key(s['pose'],t)
  W=round(width);H=round(W*h/w)
  tile=im.resize((W,H),Image.Resampling.BICUBIC,box=(x,y,min(x+w,im.width),min(y+h,im.height)))
  d=ImageDraw.Draw(tile,'RGBA');scale=W/w
  def xy(u,v):return ((u-x)*scale,(v-y)*H/h)
  for op in s.get('fx',[]):
   name,a,b,p,*args=op
   if not a<=t<b:continue
   z=ease((t-a)/min(.49,b-a));color=(255,182,35,242)
   if name=='pointer':
    u,v=xy(*key(p,t))
    pts=[(u+dx,v+dy) for dx,dy in [(0,0),(5,60),(19,46),(29,68),(40,63),(30,42),(51,41),(0,0)]]
    d.line(pts,'white',10,joint='curve');d.polygon(pts,'#172132')
   elif name=='pulse':
    u,v=xy(*p);q=(t-a)/(b-a);r=16+42*ease(q)
    d.ellipse((u-r,v-r,u+r,v+r),outline=(255,174,25,round(255*(1-q))),width=6)
   elif name=='type':
    u,v=xy(*p);txt,size,secs,*until=args;f=font(round(size*scale))
    n=sum(t-a>=tt for tt in secs) if isinstance(secs,list) else int(len(txt)*min(1,(t-a)/secs))
    st=txt[:n];end=u+d.textlength(st,font=f)
    check(end<W-3,'文字超宽，需换行或调整裁区')
    d.text((u,v),st,font=f,fill='#1b232e',anchor='lt')
    if (not until or t<until[0]) and (n<len(txt) or int((t-a)*2)%2==0):d.line((end+2,v-3,end+2,v+f.size+2),'#df8626',3)
   else:
    u,v=xy(*p[:2]);U,V=xy(*p[2:])
    if name=='clear':d.rectangle((u,v,U,V),args[0] if args else 'white')
    elif name=='select':d.rectangle((u,v,u+(U-u)*ease((t-a)/(args[0] if args else .55)),V),(59,139,255,86))
    elif name=='circle':
     pts=[]
     for i in range(1+round(110*z)):
      r=.84+i*.061
      pts.append(((u+U)/2+(U-u)*.51*math.cos(r)+2*math.sin(3*r),(v+V)/2+(V-v)*.52*math.sin(r)-4*math.cos(r)+1.5*math.cos(5*r)))
     if len(pts)>1:d.line(pts,color,7,joint='curve')
    elif name in ['underline','strike']:
     d.line((u,v,u+(U-u)*z,v+(V-v)*z),color if name=='underline' else '#242424',6)
    else:raise ValueError(name)
  r=min(s.get('radius',30),W//2,H//2)
  if abs(angle)>.04:
   m=Image.new('L',(W,H));ImageDraw.Draw(m).rounded_rectangle((0,0,W-1,H-1),r,255)
   tile.putalpha(m);tile=tile.rotate(angle,Image.Resampling.BICUBIC,expand=True)
   W,H=tile.size;m=tile.getchannel('A')
   shade=Image.new('L',(W+128,H+128));shade.paste(53,(64,64,W+64,H+64),m);shade=shade.filter(ImageFilter.GaussianBlur(26))
  else:m,shade=masks(W,H,r)
  X,Y=round(cx-W/2),round(cy-H/2)
  bg.paste('#1b3147',(X-64,Y-47,X+W+64,Y+H+81),shade)
  bg.paste(tile,(X,Y),m)
def audit(path,job):
 count=0;prev=None;delta=[];dark=[];stamps=[]
 with av.open(str(path)) as c:
  check(bool(c.streams.audio)==bool(job.get('audio')),'音轨')
  for f in c.decode(video=0):
   check(abs(f.time-count/job['fps'])<.001,'时间戳')
   arr=f.to_ndarray(format='gray').astype('int16')
   if arr.mean()<5:dark.append(count)
   if prev is not None:delta.append(round(float(np.abs(arr-prev).mean()),5))
   if count%job['fps']==job['fps']//2:stamps.append(f.to_image().resize((216,384)))
   prev=arr;count+=1
 check(count==round(job['duration']*job['fps']) and not dark,'完整性')
 sheet=Image.new('RGB',(216*len(stamps),384))
 for i,im in enumerate(stamps):sheet.paste(im,(216*i,0))
 sheet.save(path.with_suffix('.jpg'),quality=93)
 path.with_suffix('.qc.json').write_text(json.dumps(dict(frames=count,exact=delta.count(0),peak=max(delta),mad=delta)),encoding='utf8')
def render(j,path):
 check(not path.exists(),'请用新版本名')
 W,H=j.get('canvas',[1080,1920]);fps=j['fps'];n=round(j['duration']*fps)
 check(n>=fps and 1<=fps<=120,'时长或帧率')
 bg=Image.new('RGB',(1,2));bg.putdata([ImageColor.getrgb(i) for i in j.get('paper',['#EBF1F5','#FAF7F1'])]);bg=bg.resize((W,H))
 for s in j['layers']:
  for op in s.get('fx',[]):
   if op[0] in ['type','pointer','select','clear']:check(j.get('demo'),'合成操作必须标注演示')
 layers=[Layer(s) for s in j['layers']]
 cmd=[FF,'-v','error','-n','-f','rawvideo','-s',f'{W}x{H}','-pix_fmt','rgb24','-r',str(fps),'-i','-']
 if j.get('audio'):cmd+=['-ss',str(j.get('audio_in',0)),'-i',j['audio'],'-map','0:v','-map','1:a:0','-c:a','aac','-b:a','192k']
 else:cmd+=['-an']
 cmd+=['-t',str(n/fps),'-c:v','libx264','-preset','veryfast','-threads','6','-pix_fmt','yuv420p','-crf','15','-movflags','+faststart',str(path)]
 p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
 try:
  for i in range(n):
   frame=bg.copy()
   for l in layers:l.draw(frame,i/fps)
   if j.get('demo'):
    d=ImageDraw.Draw(frame);x=round(.075*W);y=round(.795*H)
    d.rounded_rectangle((x,y,x+181,y+52),26,'#243141')
    d.ellipse((x+18,y+20,x+30,y+32),'#FFF589');d.text((x+45,y+26),'交互演示',font=font(28),fill='white',anchor='lm')
   p.stdin.write(frame.tobytes())
 finally:
  p.stdin.close();p.wait()
  for l in layers:
   if l.reader:l.reader.close()
 check(p.returncode==0,'编码失败');audit(path,j)
if __name__=='__main__':
 for arg in sys.argv[1:]:
  path=Path(arg);job=json.loads(path.read_text('utf-8-sig'))
  render(job,path.with_suffix('.mp4'));print(path,flush=True)
