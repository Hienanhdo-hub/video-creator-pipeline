#!/usr/bin/env python3
"""Daily Video Studio — local Vietnamese narration, Blender animation, LumReels/HyperFrames render."""
import argparse,json,os,re,sys,subprocess,hashlib,time,shutil
from pathlib import Path
import numpy as np
import soundfile as sf
ROOT=Path(__file__).resolve().parent
SR=48000;FPS=30
def run(*cmd,env=None): subprocess.run([str(x) for x in cmd],check=True,env=env)
def ff(*cmd):run('ffmpeg','-hide_banner','-loglevel','error','-y',*cmd)
def probe(p):return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)]))
def parse(text):
    if '**4. Kịch bản chi tiết' in text:text=text.split('**4. Kịch bản chi tiết',1)[1].split('**5. Quy trình',1)[0]
    text=re.sub(r'\[Chuyển sang giọng nhân vật[^\]]*\]','<CHAR>',text)
    text=re.sub(r'\[Quay lại giọng kể[^\]]*\]','</CHAR>',text)
    text=text.replace(chr(96),'').replace('\\','').replace('\u00a0',' ')
    blocks=[]; b={'title':'','target':None,'text':[]}
    def secs(s):m,v=map(int,s.split(':'));return m*60+v
    for ln in text.splitlines():
        ln=ln.strip().replace('**','')
        if not ln:continue
        tm=re.search(r'\[(\d+:\d+)\s*[–—-]\s*(\d+:\d+)\]\s*(.*)',ln)
        if tm:
            if b['text']:blocks.append(b)
            b={'title':tm[3].strip(),'target':secs(tm[2])-secs(tm[1]),'text':[]};continue
        if re.match(r'^[*(\s]*(SFX|BGM|MUSIC)\s*:',ln,re.I):continue
        if ln.startswith('#'):
            if b['text']:blocks.append(b)
            b={'title':ln.lstrip('# ').strip(),'target':None,'text':[]};continue
        if 'phân đoạn):' in ln:continue
        b['text'].append(re.sub(r'\s+',' ',ln))
    if b['text']:blocks.append(b)
    if not blocks:raise ValueError('No spoken script')
    return blocks
def phrases(text):
    chunks=[];cur=[]
    for w in text.split():
        cur.append(w)
        if (len(cur)>=9 and re.search(r'[,;:.!?…]["”]?$',w)) or len(cur)>=18:
            chunks.append(' '.join(cur));cur=[]
    if cur:chunks.append(' '.join(cur))
    return chunks
def utterances(b):
    char=False;out=[]
    for p in re.split(r'(<CHAR>|</CHAR>)',' '.join(b['text'])):
        if p=='<CHAR>':char=True;continue
        if p=='</CHAR>':char=False;continue
        out.extend((s,char) for s in phrases(p))
    return out
def wav(path,a):sf.write(path,np.clip(a,-1,1),SR,subtype='PCM_16')
def read(path):
    y,r=sf.read(path,dtype='float32',always_2d=False)
    if y.ndim>1:y=y.mean(axis=1)
    if r!=SR:
        from scipy.signal import resample_poly
        from math import gcd
        g=gcd(r,SR);y=resample_poly(y,SR//g,r//g)
    return y
def trim(a):
    n=np.where(np.abs(a)>.006)[0]
    return a[max(0,n[0]-int(.06*SR)):min(len(a),n[-1]+int(.09*SR))] if len(n) else a
def build_voice(a,blocks):
    work=a.work;env=dict(os.environ);ref=None
    if a.voice_ref:
        if not a.consent:raise SystemExit('Clone requires --consent: you own the voice or have the speaker permission.')
        if a.engine!='vieneu':raise SystemExit('Piper cannot clone this reference.')
        env.update({'LUMREELS_HOME':str(work/'voice_home'),'LUMREELS_VOICES_DIR':str(work/'voice_home'/'voices'),'LUMREELS_PYTHON':sys.executable})
        meta=work/'voice_ref.json'
        if not meta.exists():run('node',ROOT/'voice_prepare.mjs',a.lumreels,a.voice_ref,meta,'--consent',env=env)
        ref=Path(json.loads(meta.read_text())['reference'])
    if a.engine=='vieneu':
        from vieneu import Vieneu
        tts=Vieneu(device='cpu',backend='onnx',precision=a.precision,threads=a.threads)
        voice=a.voice
        if ref:
            emb,codes=tts.encode_reference(str(ref));voice={'speaker_emb':np.asarray(emb,dtype=np.float32),'codes':np.asarray(codes,dtype=np.int64)}
            np.savez(work/'voice_embedding.npz',**voice)
        def synth(t,p):tts.save(tts.infer(t,voice=voice),str(p))
    else:
        from piper import PiperVoice,SynthesisConfig
        if not a.piper_model:raise SystemExit('Explicit Piper fallback needs --piper-model')
        tts=PiperVoice.load(a.piper_model)
        def synth(t,p):sf.write(p,np.concatenate([x.audio_float_array for x in tts.synthesize(t,SynthesisConfig(length_scale=1.05))]),tts.config.sample_rate)
    arr=[];cues=[];segments=[];offset=0
    cache=work/'phrases';cache.mkdir(exist_ok=True)
    for j,b in enumerate(blocks):
        t=0;pieces=[];local=[]
        for k,(text,char) in enumerate(utterances(b)):
            raw=cache/f'{j}-{k}.raw.wav';out=cache/f'{j}-{k}.wav'
            if not out.exists():
                if char and 'Một...' in text and 'ba' in text:
                    words=[]
                    for n,w in enumerate(['Một.','Hai.','Ba.']):
                        pp=cache/f'{j}-{k}-{n}.wav';synth(w,pp);words.append(trim(read(pp)))
                    wav(raw,np.concatenate([words[0],np.zeros(int(.65*SR)),words[1],np.zeros(int(.65*SR)),words[2]]))
                else:synth(text,raw)
                filt='highpass=f=60,lowpass=f=12000,acompressor=threshold=0.14:ratio=2'
                if char:filt='rubberband=pitch=0.72,highpass=f=60,lowpass=f=4200,acompressor=threshold=0.11:ratio=3,aecho=0.8:0.72:85:0.17'
                ff('-i',raw,'-af',filt,'-ar',SR,'-ac',1,out)
            y=trim(read(out));y*=.68/max(.03,float(np.max(np.abs(y))))
            if len(y)<.08*SR:raise RuntimeError('TTS yielded no audio')
            dt=len(y)/SR;local.append({'a':t,'b':t+dt,'text':text,'character':char,'segment':j});pieces.append(y);t+=dt
            gap=.19 if re.search(r'[.!?]["”]?$',text) else .09
            pieces.append(np.zeros(round(gap*SR)));t+=gap
            print(f'VOICE {j+1} phrase {k+1}: {dt:.2f}s',flush=True)
        x=np.concatenate(pieces);target=round((b['target'] or len(x)/SR)*FPS)/FPS
        speed=len(x)/SR/max(.1,target-.13)
        p=work/f'raw-{j}.wav';q=work/f'fit-{j}.wav';wav(p,x)
        ff('-i',p,'-af',f'rubberband=tempo={speed:.8f},apad,atrim=duration={target}',q)
        y=read(q)[:round(target*SR)];y=np.pad(y,(0,max(0,round(target*SR)-len(y))));arr.append(y)
        for c in local:c['a']=offset+c['a']/speed;c['b']=min(offset+target,offset+c['b']/speed);cues.append(c)
        segments.append({'title':b['title'],'start':offset,'end':offset+target,'speed':speed});offset+=target
    x=np.concatenate(arr);wav(work/'narration.wav',x)
    return x,cues,segments
TOKENS=[('key','chìa khóa|mất đồ|mất lặt vặt|giấu đi|món đồ'),('village','làng|vùng quê|hẻo lánh|gia đình'),('incense','nhang|bát hương|cô hồn|cưu mang|trú ngụ'),('stairs','gầm cầu thang|góc buồng|góc khuất'),('sorcerer','thầy pháp|thầy bói|tà thuật|tà đạo|bùa chú'),('jar','hũ sành|vật dẫn|bức tượng|yểm|giam cầm|xiềng xích'),('door','khe cửa|kẻ gian|luồn qua|bí mật|thì thầm'),('chest','kho tiền|thần giữ của|giàu có|tham lam'),('clock','12 giờ|nửa đêm|giữa khuya|tích tắc|đêm khuya'),('offering','bát cháo|đĩa thịt|thịt sống|cúng'),('woman','cô vợ|người vợ|cô chết lặng|đèn dầu|lén thức'),('creature','tứ chi|bóng người|bò lổm|mắt trắng|cổ nó|bóng ấy|mèo gào'),('dawn','sáng hôm sau|nứt toác|co quắp|nằm co'),('bed','gầm giường|trong phòng|đêm nay|góc tối'),('eyes','nhìn ngược lại|đôi mắt trắng dã')]
def pick(text,prev):
    if 'Một...' in text and 'ba' in text:return 'count'
    m=[k for k,p in TOKENS if re.search(p,text,re.I)]
    return m[-1] if m else prev
def plan(cues,segs):
    shots=[]
    for si,b in enumerate(segs):
        cc=[c for c in cues if c['segment']==si];start=b['start'];kind='village';group=[]
        for c in cc:
            k=pick(c['text'],kind)
            if group and ((k!=kind and c['a']-start>=2.4) or c['a']-start>=7.5 or c['character']):
                shots.append(dict(start=round(start*FPS)/FPS,end=round(c['a']*FPS)/FPS,kind=kind,caption=' '.join(group),segment=si));start=c['a'];group=[];kind=k
            elif not group:kind=k
            group.append(c['text'])
        if group:shots.append(dict(start=round(start*FPS)/FPS,end=b['end'],kind=kind,caption=' '.join(group),segment=si))
    for i,s in enumerate(shots):
        s['index']=i;s['seed']=747+i*313;s['end']=shots[i+1]['start'] if i+1<len(shots) else segs[-1]['end']
        s['title']=segs[s['segment']]['title'] if i==0 or shots[i-1]['segment']!=s['segment'] else ''
    return shots
def mix(narration,shots,work):
    N=len(narration);t=np.arange(N,dtype=np.float32)/SR;r=np.random.default_rng(183)
    bg=(np.sin(2*np.pi*43*t)*.009+np.sin(2*np.pi*65.4*t)*.006)*(0.5+.5*np.sin(.22*t)**2)
    bg+=np.convolve(r.normal(0,1,N).astype(np.float32),np.ones(120,dtype=np.float32)/120,'same')*.042
    def add(st,x,amp):
        i=round(st*SR);j=min(N,i+len(x));bg[i:j]+=x[:j-i]*amp
    def tone(f,d,dec):
        t=np.arange(round(d*SR))/SR;return np.sin(2*np.pi*f*t)*np.exp(-t*dec)
    for s in shots:
        a=s['start'];b=s['end'];k=s['kind']
        if s['segment'] in [1,2] and s['index']%2==0 and b-a>.4:
            u=np.arange(round(min(b-a,4.2)*SR))/SR;f=[196,220,246.9,293.7][s['index']%4];e=np.minimum(1,u/.4)*np.minimum(1,(u[-1]-u)/.7)
            add(a,(np.sin(2*np.pi*f*u+.12*np.sin(2*np.pi*4.7*u))+.14*np.sin(4*np.pi*f*u))*e,.025)
        if k=='key':
            for j in range(4):add(a+.1+j*.2,tone(440+j*124,.19,22),.036)
        if k in ('jar','sorcerer','creature','count'):add(a+.12,tone(48,1.3,3.7)+.25*tone(96,1.3,4.9),.078)
        if k=='incense':add(a+.2,tone(181,3.1,.85)+.3*tone(362,3.1,1.5),.04)
        if k=='clock':
            for st in np.arange(a+.1,b,1.0):add(st,tone(1420,.05,80),.021)
        if k in ('door','woman'):
            for st in np.arange(a+.3,min(b,a+2),.64):add(st,tone(55,.32,8),.041)
        if k in ('stairs','eyes','bed'):
            u=np.arange(round(.6*SR))/SR;add(a+.2,r.normal(0,1,len(u))*np.sin(np.pi*u/.6)**2,.008)
    env=np.abs(narration);step=SR//50;e=np.asarray([np.max(env[i:i+step]) for i in range(0,N,step)])
    bg*=1-.55*np.clip(np.interp(np.arange(N),np.arange(len(e))*step,e)/.2,0,1)
    wav(work/'soundtrack.wav',np.tanh((narration*.92+bg)*1.10)*.87)
def ts(t):
    ms=round(max(0,t)*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000);return f'{h:02}:{m:02}:{s:02},{ms:03}'
def html(payload,dur,offset):
    data=json.dumps(payload,ensure_ascii=False).replace('</','<\\/')
    js=(ROOT/'visuals.js').read_text()
    return f'''<!doctype html><html lang="vi"><head><meta charset="UTF-8"><meta name="viewport" content="width=1080,height=1920"><link rel="stylesheet" href="./lib/fonts/fonts.css"><script src="./lib/vendor/gsap.min.js"></script><script src="./lib/runtime/scene.js"></script><style>html,body{{margin:0;width:1080px;height:1920px;overflow:hidden;background:#091016}}#root{{position:relative;width:1080px;height:1920px;overflow:hidden}}canvas{{width:1080px;height:1920px}}</style></head><body><div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-fps="30" data-width="1080" data-height="1920"><canvas id="screen" width="1080" height="1920"></canvas></div><script>const DATA={data};const OFFSET={offset};</script><script>{js}</script><script>VideoScene.define({{duration:{dur},fps:30,width:1080,height:1920,async setup(){{await VideoScene.fontsReady(["700 48px 'Be Vietnam Pro'","700 90px 'Playfair Display'"]);Studio.init();}},render(t){{Studio.draw(t+OFFSET);}}}});</script></body></html>'''
def render(a,z):
    work=a.work;segs=z['segments'];dur=segs[-1]['end'];env=dict(os.environ)
    env.update({'CHROME_PATH':str(a.chrome),'HYPERFRAMES_BROWSER_PATH':str(a.chrome),'LUMREELS_SKIP_UPDATE':'1','HYPERFRAMES_NO_TELEMETRY':'1','HYPERFRAMES_NO_UPDATE_CHECK':'1','DO_NOT_TRACK':'1'})
    payload={**z,'title':a.title,'duration':dur,'motion':json.loads((work/'motion.json').read_text())}
    clips=[]
    for i,s in enumerate(segs):
        d=s['end']-s['start'];clip=work/f'chapter-{i:02}.mp4';clips.append(clip)
        folder=work/f'scene-{i:02}';folder.mkdir(exist_ok=True)
        content=html(payload,d,s['start']); fingerprint=hashlib.sha256((content+a.quality).encode()).hexdigest(); stamp=folder/'render.sha256'
        if clip.exists() and stamp.exists() and stamp.read_text()==fingerprint and abs(float(probe(clip)['format']['duration'])-d)<.08:continue
        (folder/'index.html').write_text(content,encoding='utf-8')
        run('node',a.lumreels/'engine/render.mjs',folder,'-o',clip,'--quality',a.quality,env=env)
        stamp.write_text(fingerprint)
    concat=work/'concat.txt'
    concat.write_text('\n'.join("file '"+str(x).replace("'","'\\''")+"'" for x in clips)+'\n')
    ff('-f','concat','-safe',0,'-i',concat,'-i',work/'soundtrack.wav','-map','0:v:0','-map','1:a:0','-c:v','libx264','-preset','veryfast','-crf','24','-maxrate','1900k','-bufsize','3800k','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-ar','48000','-t',dur,'-movflags','+faststart',a.out)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['script','out','work','lumreels','chrome']:p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--title',default='Chuyện kể');p.add_argument('--engine',choices=['vieneu','piper'],default='vieneu')
    p.add_argument('--voice',default='Xuân Vĩnh');p.add_argument('--voice-ref',type=Path);p.add_argument('--consent',action='store_true');p.add_argument('--piper-model',type=Path)
    p.add_argument('--threads',type=int,default=4);p.add_argument('--precision',choices=['int8','fp32'],default='int8');p.add_argument('--duration',type=float)
    p.add_argument('--quality',choices=['draft','looks','delivery'],default='draft');p.add_argument('--prepare-only',action='store_true');p.add_argument('--render-only',action='store_true');p.add_argument('--plan',type=Path)
    a=p.parse_args()
    for k in ['script','out','work','lumreels','chrome','voice_ref','piper_model','plan']:
        if getattr(a,k):setattr(a,k,getattr(a,k).resolve())
    if a.voice_ref and not a.consent:raise SystemExit('Voice-reference consent required.')
    a.work.mkdir(parents=True,exist_ok=True);a.out.parent.mkdir(parents=True,exist_ok=True)
    text=a.script.read_text(encoding='utf-8-sig');refhash=hashlib.sha256(a.voice_ref.read_bytes()).hexdigest() if a.voice_ref else '';identity=hashlib.sha256((text+str(a.engine)+str(a.voice)+refhash+str(a.duration)+a.precision).encode()).hexdigest()
    manifest=a.work/'identity'
    if manifest.exists() and manifest.read_text()!=identity:raise SystemExit('Choose fresh --work for a different script/voice.')
    manifest.write_text(identity)
    work=a.work
    if not a.render_only:
        blocks=parse(text)
        if a.duration and not any(b['target'] for b in blocks):
            n=[sum(len(x.split()) for x in b['text']) for b in blocks]
            for b,w in zip(blocks,n):b['target']=round(a.duration*w/sum(n)*FPS)/FPS
            blocks[-1]['target']+=a.duration-sum(b['target'] for b in blocks)
        audio=work/'audio.json'
        if audio.exists():z=json.loads(audio.read_text());cues,segs=z['cues'],z['segments'];n=read(work/'narration.wav')
        else:n,cues,segs=build_voice(a,blocks);audio.write_text(json.dumps({'cues':cues,'segments':segs},ensure_ascii=False))
        shots=plan(cues,segs)
        if a.plan:
            custom=json.loads(a.plan.read_text()); 
            for i,k in custom.get('kinds',{}).items():shots[int(i)]['kind']=k
        mix(n,shots,work)
        (work/'captions.srt').write_text('\n'.join(f'{i+1}\n{ts(c["a"])} --> {ts(c["b"])}\n{c["text"]}\n' for i,c in enumerate(cues)),encoding='utf-8')
        z={'shots':shots,'cues':cues,'segments':segs};(work/'timeline.json').write_text(json.dumps(z,ensure_ascii=False))
        run('blender','-b','--threads','4','--python',ROOT/'blender_motion.py','--',work/'timeline.json',work/'motion.json',work/'motion.blend')
        print('PREPARED',len(shots),'shots',len(cues),'cues',segs[-1]['end'],'seconds',flush=True)
    else:z=json.loads((work/'timeline.json').read_text())
    if a.prepare_only:return
    render(a,z)
    info=probe(a.out);v=next(s for s in info['streams'] if s['codec_type']=='video');au=next(s for s in info['streams'] if s['codec_type']=='audio')
    assert int(v['width'])==1080 and int(v['height'])==1920 and v['r_frame_rate']=='30/1'
    assert abs(float(info['format']['duration'])-z['segments'][-1]['end'])<0.12
    run('ffmpeg','-v','error','-xerror','-i',a.out,'-f','null','-')
    report={'seconds':float(info['format']['duration']),'width':1080,'height':1920,'fps':30,'video':v['codec_name'],'audio':au['codec_name'],'shots':len(z['shots']),'cues':len(z['cues']),'voice_engine':a.engine,'clone':bool(a.voice_ref),'size':a.out.stat().st_size}
    (work/'qa.json').write_text(json.dumps(report,indent=2));print('QA_OK',report,flush=True)
if __name__=='__main__':main()
