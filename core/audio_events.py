"""Optional local audio templates. Matches are candidate events, never confirmed kills."""
from pathlib import Path
import subprocess
import math
from statistics import median

GAMES=('Genel','PUBG','Fortnite','Valorant','CS2','COD','Free Fire')
ROOT=Path.home()/'SBEditor'

def template_files(game,root=None):
    root=Path(root or ROOT/'sound_templates')
    return sorted(p for folder in (root/'Genel',root/game) for p in folder.glob('*') if p.suffix.lower() in ('.wav','.mp3','.flac','.ogg'))[:12] if game!='Genel' else sorted(p for p in (root/'Genel').glob('*') if p.suffix.lower() in ('.wav','.mp3','.flac','.ogg'))[:12]

def fingerprint(samples):
    import numpy as np
    a=np.asarray(samples,dtype=np.float32);hop=160;size=320
    if len(a)<size:return np.zeros((0,9),dtype=np.float32)
    frames=np.lib.stride_tricks.sliding_window_view(a,size)[::hop];spec=np.abs(np.fft.rfft(frames*np.hanning(size),axis=1))
    bands=np.stack([np.sqrt((spec[:,lo:hi]**2).mean(axis=1)) for lo,hi in [(1,4),(4,8),(8,16),(16,32),(32,48),(48,80),(80,120),(120,161)]],axis=1)
    energy=np.sqrt((frames**2).mean(axis=1));return np.concatenate([np.log1p(bands),np.log1p(energy[:,None])],axis=1)

def match(features,template,threshold=.83):
    import numpy as np
    n=len(template)
    if n<4 or len(features)<n:return []
    t=template-template.mean(axis=0);norm=np.linalg.norm(t)
    if norm<.001:return []
    hits=[]
    for start in range(0,len(features)-n+1,2):
        x=features[start:start+n];z=x-x.mean(axis=0);den=np.linalg.norm(z)*norm
        if den<.001 or x[:,-1].max()<2:continue
        score=float((z*t).sum()/den)
        if score>=threshold:hits.append((start*20,score))
    # Keep strongest per second, no duplicated overlapping detections.
    out=[]
    for t,s in sorted(hits,key=lambda x:-x[1]):
        if all(abs(t-a)>900 for a,_ in out):out.append((t,s))
    return sorted(out)

def scan_templates(path,ffmpeg,game,cancel=lambda:False,process=lambda p:None):
    import numpy as np
    files=template_files(game)
    if not files:return []
    patterns=[]
    for p in files:
        if cancel():return []
        try:
            r=subprocess.run([ffmpeg,'-v','error','-i',str(p),'-t','2','-vn','-ac','1','-ar','8000','-f','s16le','-'],capture_output=True,timeout=10)
            if not r.returncode:
                t=fingerprint(np.frombuffer(r.stdout[:len(r.stdout)//2*2],dtype='<i2'))
                if len(t)>=4:patterns.append(t)
        except (OSError,subprocess.TimeoutExpired):continue
    if not patterns:return []
    p=subprocess.Popen([ffmpeg,'-v','error','-i',str(path),'-vn','-ac','1','-ar','8000','-f','s16le','-'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));process(p)
    offset=0;carry=b'';hits=[]
    try:
        while not cancel():
            data=p.stdout.read(8000*2*12)
            if not data:break
            block=carry+data;features=fingerprint(np.frombuffer(block[:len(block)//2*2],dtype='<i2'))
            base=offset-len(carry)//16
            for t in patterns:hits.extend((max(0,base+a),round(s,3)) for a,s in match(features,t))
            offset+=len(data)//16;carry=block[-32000:]
    finally:
        if p.poll() is None:p.kill()
        p.wait();p.stdout.close();process(None)
    result=[]
    for t,s in sorted(hits,key=lambda x:-x[1]):
        if all(abs(t-a)>1000 for a,_ in result):result.append((t,s))
    return sorted(result)[:10000]
