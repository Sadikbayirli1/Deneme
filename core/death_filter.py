"""Calibrated HUD template matching. No uncalibrated semantic death claims."""
import subprocess
import numpy as np
from core.kill_scan import crop_bounds,valid_region,FLAGS
W,H=112,56
STEP=250

def _descriptor(raw):
    a=np.frombuffer(raw,dtype=np.uint8).astype(np.float32).reshape(H,W)
    # Edges emphasize static lettering over the moving scene behind it.
    x=np.diff(a,axis=1).ravel(); y=np.diff(a,axis=0).ravel()
    v=np.concatenate((x,y)); norm=float(np.linalg.norm(v))
    if norm/np.sqrt(v.size)<8:return None
    return v/norm

def validate_template(data):
    if not isinstance(data,dict) or not valid_region(data.get('region')):raise ValueError('Ölüm alanı geçersiz.')
    raw=bytes.fromhex(data['gray'])
    if len(raw)!=W*H or _descriptor(raw) is None:raise ValueError('Belirgin, sabit bir ölüm/izleme yazısı seç.')
    return raw

def _filter(region,meta):
    x,y,w,h=crop_bounds(region,meta['width'],meta['height'])
    return f'crop={w}:{h}:{x}:{y}:exact=1,scale={W}:{H}:flags=bicubic,format=gray'

TYPES=('Ölüm','İzleme','Killcam')
MAX_TEMPLATES=9
SHIFT=3
MATCH_THRESHOLD=.88


def _edges(raw):
    a=np.frombuffer(raw,dtype=np.uint8).reshape(H,W).astype(np.float32)
    # Signed central differences suppress uniform brightness/background changes.
    g=np.zeros((H,W,2),dtype=np.float32)
    g[:,1:-1,0]=(a[:,2:]-a[:,:-2])*.5
    g[1:-1,:,1]=(a[2:,:]-a[:-2,:])*.5
    return g


class MaskedTemplate:
    """Sparse stable signed edges with small translation tolerance."""
    def __init__(self,data):
        anchor=validate_template(data)
        frames=[anchor]
        for sample in data.get('samples',[])[:7]:
            try:
                raw=bytes.fromhex(sample)
                if len(raw)==W*H:frames.append(raw)
            except (TypeError,ValueError):continue
        first=_edges(anchor);stack=np.stack([_edges(r) for r in frames]);median=np.median(stack,axis=0)
        strength=np.linalg.norm(first,axis=2)
        stable=(np.linalg.norm(median-first,axis=2)<=np.maximum(14,strength*.48))
        # Favor high contrast, recurring edges and omit borders needed for shift search.
        mask=stable & (strength>=max(24,float(np.quantile(strength,.87))))
        mask[:SHIFT+1]=False;mask[-SHIFT-1:]=False;mask[:,:SHIFT+1]=False;mask[:,-SHIFT-1:]=False
        ys,xs=np.nonzero(mask)
        if len(ys)<24:raise ValueError('Sabit, yüksek kontrastlı yazı veya simge seç.')
        if len(ys)>700:
            order=np.argsort(strength[ys,xs])[-700:];ys,xs=ys[order],xs[order]
        self.reference=median[ys,xs];self.norms=np.linalg.norm(self.reference,axis=1)
        self.refnorm=float(np.linalg.norm(self.reference));self.samples=len(frames)
        if self.refnorm<100:raise ValueError('Şablon kontrastı yetersiz.')
        shifts=sorted([(y,x) for y in range(-SHIFT,SHIFT+1) for x in range(-SHIFT,SHIFT+1)],key=lambda p:abs(p[0])+abs(p[1]))
        self.shifts=shifts
        self.ys=ys[None,:]+np.array([y for y,x in shifts])[:,None]
        self.xs=xs[None,:]+np.array([x for y,x in shifts])[:,None]

    def score(self,raw):
        return self.score_edges(_edges(raw))

    def score_edges(self,g,align=False):
        def compare(ys,xs):
            candidates=g[ys,xs];length=np.linalg.norm(candidates,axis=2)
            dots=np.sum(candidates*self.reference,axis=2)
            cosine=dots.sum(axis=1)/np.maximum(1.,np.linalg.norm(candidates,axis=(1,2))*self.refnorm)
            # A few shared strokes or low-contrast background noise are insufficient.
            aligned=(dots>=.72*length*self.norms)&(length>=.38*self.norms)
            coverage=aligned.mean(axis=1)
            return np.where(coverage>=.76,cosine,0.)
        direct=float(compare(self.ys[:1],self.xs[:1])[0])
        if direct>=MATCH_THRESHOLD and not align:return direct
        scores=compare(self.ys,self.xs) if align else compare(self.ys[1:],self.xs[1:])
        if align:
            i=int(np.argmax(scores));return float(scores[i]),self.shifts[i]
        return max(direct,float(scores.max()))


def capture_template(path,ff,meta,region,pos,kind='Ölüm'):
    if kind not in TYPES:raise ValueError('Şablon türü geçersiz.')
    p=subprocess.run([ff,'-v','error','-ss',str(max(0,pos)/1000),'-noautorotate','-i',str(path),'-an','-frames:v','4','-vf','fps=4:start_time=0,'+_filter(region,meta),'-f','rawvideo','-pix_fmt','gray','pipe:1'],capture_output=True,timeout=20,creationflags=FLAGS)
    if p.returncode:raise ValueError('Ölüm şablonu alınamadı.')
    frames=[p.stdout[i:i+W*H] for i in range(0,len(p.stdout),W*H) if len(p.stdout[i:i+W*H])==W*H]
    if not frames:raise ValueError('Şablon karesi bulunamadı.')
    data={'region':list(region),'gray':frames[0].hex(),'kind':kind,'samples':[]}
    ref=MaskedTemplate(data)
    # Do not learn an unrelated screen if HUD disappears just after selection.
    for raw in frames[1:]:
        similarity,(dy,dx)=ref.score_edges(_edges(raw),align=True)
        if similarity>=MATCH_THRESHOLD:
            img=np.frombuffer(raw,dtype=np.uint8).reshape(H,W)
            padded=np.pad(img,SHIFT,mode='edge')
            aligned=padded[SHIFT+dy:SHIFT+dy+H,SHIFT+dx:SHIFT+dx+W]
            data['samples'].append(aligned.tobytes().hex())
    try:MaskedTemplate(data)
    except ValueError:data['samples']=[];MaskedTemplate(data)
    return data


def templates_from(data):
    """Read new collections and migrate legacy one-template JSON without changing it."""
    if not isinstance(data,dict):raise ValueError('Şablon kaydı geçersiz.')
    entries=data.get('templates') if 'templates' in data else ([data] if data.get('region') else [])
    if not isinstance(entries,list) or len(entries)>MAX_TEMPLATES:raise ValueError('Şablon listesi geçersiz.')
    result=[]
    for item in entries:
        if not isinstance(item,dict):raise ValueError('Şablon kaydı geçersiz.')
        kind=item.get('kind','Ölüm')
        if kind not in TYPES:raise ValueError('Şablon türü geçersiz.')
        validate_template(item);result.append(dict(item,kind=kind))
    return result


def add_template(collection,item):
    entries=templates_from(collection or {})
    if len(entries)>=MAX_TEMPLATES:raise ValueError('En fazla 9 şablon. Önce eski bir şablonu kaldır.')
    MaskedTemplate(item)
    return {'schema':2,'templates':entries+[item]}

def score(raw,ref):
    v=_descriptor(raw)
    return float(np.dot(v,ref)) if v is not None else 0.

def matches_to_intervals(scores,total,threshold=.93):
    out=[];start=None
    for i,s in enumerate(scores+[0.]):
        if s>=threshold:
            if start is None:start=i
        elif start is not None:
            if i-start>=3:
                a=start*STEP;b=min(total,i*STEP)
                if b>a:out.append((a,b))
            start=None
    return out

def scan_deaths(path,ff,meta,template,cancel=lambda:False,process=lambda p:None,report=lambda kind,a,b:None):
    from core.auto_director import _merge
    entries=templates_from(template)
    if not entries or cancel():return []
    refs=[MaskedTemplate(t) for t in entries]
    # Decode source once, even if templates are in different regions. Stack tiny ROIs.
    n=len(entries);scores=[[] for _ in entries]
    if n==1:
        graph='[0:v]fps=4,'+_filter(entries[0]['region'],meta)+'[out]'
    else:
        graph='[0:v]fps=4,split='+str(n)+''.join(f'[s{i}]' for i in range(n))+';'
        graph+=';'.join(f'[s{i}]'+_filter(t['region'],meta)+f'[r{i}]' for i,t in enumerate(entries))+';'
        graph+=''.join(f'[r{i}]' for i in range(n))+f'vstack=inputs={n}[out]'
    p=subprocess.Popen([ff,'-v','error','-filter_complex_threads','1','-noautorotate','-i',str(path),'-filter_complex',graph,'-map','[out]','-an','-sn','-dn','-f','rawvideo','-pix_fmt','gray','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=FLAGS);process(p)
    try:
        while not cancel():
            raw=p.stdout.read(W*H*n)
            if len(raw)!=W*H*n:break
            for i,ref in enumerate(refs):scores[i].append(ref.score(raw[i*W*H:(i+1)*W*H]))
        if cancel():return []
        if p.wait(timeout=15):raise RuntimeError('Ölüm şablonu taraması başarısız.')
        out=[]
        for t,series in zip(entries,scores):
            intervals=matches_to_intervals(series,meta['duration_ms'],MATCH_THRESHOLD)
            for a,b in intervals:report(t['kind'],a,b)
            out.extend(intervals)
        return _merge(out)
    finally:
        if p.poll() is None:p.kill();p.wait()
        if p.stdout:p.stdout.close()
        process(None)

def trim_deaths(clips,intervals,events):
    """Only remove matched portions; preserve a 350 ms guard around verified kills."""
    from dataclasses import replace
    from core.auto_director import _merge
    if not intervals:return list(clips),0,0
    forbidden=_merge([(int(a),int(b)) for a,b in intervals]);conflicts=0
    for t in sorted(set(events)):
        result=[]
        for a,b in forbidden:
            lo=max(a,t-350);hi=min(b,t+350)
            if hi<=lo:result.append((a,b));continue
            conflicts+=1
            if a<lo:result.append((a,lo))
            if hi<b:result.append((hi,b))
        forbidden=result
    out=[];removed=0
    for c in clips:
        spans=[(c.start,c.end)]
        for a,b in forbidden:
            new=[]
            for lo,hi in spans:
                x=max(a,lo);y=min(b,hi)
                if y<=x:new.append((lo,hi));continue
                if x-lo>=100:new.append((lo,x))
                if hi-y>=100:new.append((y,hi))
            spans=new
        # If a tiny surviving fragment contains a kill, retain original instead.
        if any(c.start<=t<c.end and not any(a<=t<b for a,b in spans) for t in events):
            out.append(c);conflicts+=1;continue
        if spans==[(c.start,c.end)]:out.append(c);continue
        removed+=c.duration-sum(b-a for a,b in spans)
        for a,b in spans:
            out.append(replace(c,start=a,end=b,transition='cut',event_ms=c.event_ms if a<=c.event_ms<b else -1,audio_event_ms=c.audio_event_ms if a<=c.audio_event_ms<b else -1,kill_badge=c.kill_badge and a<=c.event_ms<b))
    return (out,removed,conflicts) if out else (list(clips),0,conflicts+1)
