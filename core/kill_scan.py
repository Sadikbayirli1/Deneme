"""Numeric HUD recognition, independent of the Qt interface."""
import os, re, shutil, subprocess
from pathlib import Path
from dataclasses import replace
from collections import deque

FPS=8
FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)

def tesseract_path():
    for p in (os.getenv('TESSERACT_CMD'),shutil.which('tesseract'),str(Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Tesseract-OCR'/'tesseract.exe')):
        if p and Path(p).is_file():return p
    return None

def valid_region(r):
    return isinstance(r,(list,tuple)) and len(r)==4 and all(isinstance(x,(int,float)) for x in r) and 0<=r[0]<r[2]<=1 and 0<=r[1]<r[3]<=1

def crop_bounds(r,w,h):
    if not valid_region(r):raise ValueError('Sayaç alanı geçersiz.')
    x,y=max(0,round(r[0]*w)),max(0,round(r[1]*h))
    return x,y,max(2,min(w-x,round(r[2]*w)-x)),max(2,min(h-y,round(r[3]*h)-y))

def recognize(exe,raw,w,h):
    import numpy as np

    a = np.frombuffer(raw, dtype=np.uint8)

    # NEW: Preprocessing - contrast stretching + Otsu threshold
    lo, hi = np.percentile(a, (15, 98))
    if hi - lo < 22:
        return None  # Too flat, HUD not visible

    # Contrast stretching
    a = (a.astype(np.float32) - lo) * 255.0 / (hi - lo + 1e-8)
    a = np.clip(a, 0, 255).astype(np.uint8)

    # Otsu thresholding
    hist = np.bincount(a.ravel(), minlength=256)
    total = hist.sum()
    sum_total = np.sum(np.arange(256) * hist)
    sum_b = 0
    weight_b = 0
    max_var = 0
    threshold = 128
    for t in range(256):
        weight_b = np.sum(hist[:t+1])
        if weight_b == 0:
            continue
        weight_f = total - weight_b
        if weight_f == 0:
            break
        sum_b = np.sum(np.arange(t+1) * hist[:t+1])
        mean_b = sum_b / (weight_b + 1e-8)
        mean_f = (sum_total - sum_b) / (weight_f + 1e-8)
        between_class_variance = weight_b * weight_f * (mean_b - mean_f) ** 2
        if between_class_variance > max_var:
            max_var = between_class_variance
            threshold = t

    # Apply threshold
    binary = (a > threshold).astype(np.uint8) * 255

    # Create PGM with binary image
    pgm = f"P5\\n{w} {h}\\n255\\n".encode() + binary.tobytes()

    # Existing tesseract call
    p = subprocess.run([exe,"stdin","stdout","--psm","7","-l","eng","-c","tessedit_char_whitelist=0123456789","tsv"],input=pgm,capture_output=True,timeout=8,creationflags=FLAGS)
    words=[]
    for line in p.stdout.decode(errors='replace').splitlines()[1:]:
        col=line.split('\t')
        if len(col)>=12 and col[0]=='5' and col[11].strip():
            try: words.append((col[11].strip(),float(col[10])))
            except ValueError: pass
    if len(words)!=1:return None
    s,conf=words[0]
    if not re.fullmatch(r'\d{1,3}',s) or conf<55:return None
    n=int(s)
    return n if n<=100 else None

class Counter:
    """Single-match monotonic counter. Missing HUD is not a reset or a kill."""
    def __init__(self, multiple_matches=False, require_zero=False):
        self.baseline=None;self.candidate=None;self.count=0;self.first=0
        self.events=[];self.valid=0;self.samples=0;self.last_valid=None
        self.last_candidate=None;self.multiple_matches=multiple_matches;self.require_zero=require_zero
        self.notes=[];self.jumps=0;self.lower=0
    def reset_source(self,t):
        self.flush_candidate();self.baseline=None;self.candidate=None;self.count=0;self.first=t;self.last_valid=None;self.last_candidate=None
        self.note(t,"Yeni kaynak: sayaç referansı sıfırlandı (kill değil)")
    def note(self,t,msg):
        if len(self.notes)<2000:self.notes.append(f'{t/1000:.3f} sn | {msg}')
    def flush_candidate(self):
        if self.baseline is not None and self.candidate is not None and self.candidate>self.baseline and self.count:
            self.note(self.first,f'ADAY | {self.baseline} → {self.candidate} | {self.count} okuma; artış doğrulanamadı')
    def feed(self,t,n):
        self.samples+=1
        if n is None or not 0<=n<=100:
            # Tolerate intermittent OCR misses, but never join observations far apart.
            if self.last_candidate is not None and t-self.last_candidate>500:
                self.flush_candidate();self.candidate=None;self.count=0
            return
        self.last_valid=t;self.valid+=1
        if n!=self.candidate or self.last_candidate is None or t-self.last_candidate>500:
            self.flush_candidate();self.candidate=n;self.count=1;self.first=t
        else:self.count+=1
        self.last_candidate=t
        if self.baseline is None:
            if self.count>=3 and (n==0 or not self.require_zero):
                self.baseline=n;self.note(self.first,f'Başlangıç referansı: {n} (kill değil)')
            return
        if n==self.baseline:return
        if n==self.baseline+1 and self.count>=3:
            self.events.append((self.first,self.baseline,n));self.baseline=n
            self.note(self.first,f'KABUL | {n-1} → {n} | 3 tutarlı okuma')
        elif n>self.baseline+1 and self.count>=12:
            # A jump may be missed readings or a scoreboard. Do not invent events.
            self.jumps+=1;self.note(self.first,f'BELİRSİZ | {self.baseline} → {n} | kill eklenmedi; yeni referans')
            self.baseline=n
        elif n<self.baseline and self.count==3:
            self.lower+=1;self.note(self.first,f'ATLANDI | {self.baseline} → {n} | düşüş / HUD değişimi')
        if self.multiple_matches and n==0 and self.baseline>0 and self.count>=24:
            self.baseline=0;self.note(self.first,'Sıfır 3 sn sabit: yeni maç referansı (kill değil)')
    def report(self):
        rate=100*self.valid/max(1,self.samples)
        return (['Başlangıç 0 okunamadı. Sayaç alanını kontrol et veya maç ortası kaydı ayarını aç.'] if self.baseline is None and self.require_zero else [])+[f'OCR: {self.valid}/{self.samples} okunabilir kare (%{rate:.1f})',
                f'{len(self.events)} doğrulanan artış · {self.jumps} belirsiz sıçrama · {self.lower} düşüş',
                *self.notes]

def windows(events,total,before=1000,after=1000):
    out=[]
    for t,_,_ in sorted(events):
        a,b=max(0,t-before),min(total,t+after)
        if b-a<100:continue
        if out and a<=out[-1][1]:out[-1]=(out[-1][0],max(b,out[-1][1]))
        else:out.append((a,b))
    return out

def plan_kills(clips,events,total,before=1000,after=1000):
    keep=windows(events,total,before,after);kept=[];removed=[]
    if not keep:return list(clips),[],[]
    for c in clips:
        pos=c.start
        for a,b in keep:
            a,b=max(a,c.start),min(b,c.end)
            if b-a<100:continue
            if a>pos:removed.append((pos,a))
            kept.append(replace(c,start=a,end=b,transition='cut'))
            pos=b
        if pos<c.end:removed.append((pos,c.end))
    if not kept or len(kept)>1000:return list(clips),[],[]
    return kept,removed,removed[:]

def recognize_batch(exe, frames, w, h, psm=7, min_conf=55):
    """One Tesseract process per batch; page numbers preserve frame order."""
    import tempfile
    if not frames:return []
    with tempfile.TemporaryDirectory(prefix='kill_ocr_') as tmp:
        exe=str(Path(exe).resolve());root=Path(tmp); paths=[]
        for i,raw in enumerate(frames):
            p=root/f'{i:04d}.pgm';p.write_bytes(f'P5\n{w} {h}\n255\n'.encode()+raw);paths.append(p.name)
        listing=root/'frames.txt';listing.write_text('\n'.join(paths)+'\n',encoding='ascii')
        env=dict(os.environ);env['OMP_THREAD_LIMIT']='1'
        p=subprocess.run([exe,'frames.txt','stdout','--psm',str(psm),'-l','eng','-c','tessedit_char_whitelist=0123456789','tsv'],cwd=tmp,env=env,capture_output=True,timeout=15,creationflags=FLAGS)
        if p.returncode:raise RuntimeError('OCR toplu okuma başarısız: '+p.stderr.decode(errors='replace')[-180:])
        return parse_batch(p.stdout.decode(errors='replace'),len(frames),min_conf)

def parse_batch(tsv,count,min_conf=55):
    pages=[[] for _ in range(count)]
    for line in tsv.splitlines():
        col=line.split('\t')
        if len(col)<12 or col[0]!='5' or not col[11].strip():continue
        try:
            i=int(col[1])-1
            if 0<=i<count:pages[i].append((col[11].strip(),float(col[10])))
        except ValueError:continue
    return [int(a[0][0]) if len(a)==1 and re.fullmatch(r'\d{1,3}',a[0][0]) and a[0][1]>=min_conf and int(a[0][0])<=100 else None for a in pages]


def contrast_crop(raw):
    """Normalize the small HUD patch; a flat patch must not become a digit."""
    import numpy as np
    
    a = np.frombuffer(raw, dtype=np.uint8)
    lo, hi = np.percentile(a, (15, 98))
    if hi - lo < 22:
        return raw
    
    # NEW: Aggressive contrast stretching
    a = (a.astype(np.float32) - lo) * 255.0 / (hi - lo + 1e-8)
    a = np.clip(a, 0, 255).astype(np.uint8)
    
    # NEW: Otsu thresholding for binarization
    hist = np.bincount(a.ravel(), minlength=256)
    total = hist.sum()
    sum_total = np.sum(np.arange(256) * hist)
    sum_b = 0
    weight_b = 0
    max_var = 0
    threshold = 128
    for t in range(256):
        weight_b = np.sum(hist[:t+1])
        if weight_b == 0:
            continue
        weight_f = total - weight_b
        if weight_f == 0:
            break
        sum_b = np.sum(np.arange(t+1) * hist[:t+1])
        mean_b = sum_b / (weight_b + 1e-8)
        mean_f = (sum_total - sum_b) / (weight_f + 1e-8)
        between_class_variance = weight_b * weight_f * (mean_b - mean_f) ** 2
        if between_class_variance > max_var:
            max_var = between_class_variance
            threshold = t
    
    # Apply Otsu threshold
    binary = (a > threshold).astype(np.uint8) * 255
    
    return binary.tobytes()


def read_batch_robust(exe,frames,w,h):
    """Fast primary batch; retry only unreadable frames, not all frames."""
    result=recognize_batch(exe,frames,w,h)
    missing=[i for i,n in enumerate(result) if n is None]
    if missing:
        retry=[contrast_crop(frames[i]) for i in missing]
        values=recognize_batch(exe,retry,w,h,psm=8,min_conf=60)
        for i,n in zip(missing,values):result[i]=n
    return result


def bridge_verified_gaps(frames,values,w,h):
    """Use only two matching direct OCR anchors; never invent a new number.
    A tiny OCR gap can be filled only when the image edges match both anchors.
    The Counter still requires three consistent observations.
    """
    import numpy as np
    result=list(values)
    def descriptor(raw):
        a=np.frombuffer(raw,dtype=np.uint8).astype(np.float32).reshape(h,w)
        v=np.concatenate((np.diff(a,axis=0).ravel(),np.diff(a,axis=1).ravel()))
        n=float(np.linalg.norm(v))
        return v/n if n/max(1,np.sqrt(v.size))>=8 else None
    for i,n in enumerate(values):
        if n is not None:continue
        l=i-1;r=i+1
        while l>=0 and i-l<=2 and values[l] is None:l-=1
        while r<len(values) and r-i<=2 and values[r] is None:r+=1
        if l<0 or r>=len(values) or r-l>3 or values[l] is None or values[l]!=values[r]:continue
        a,b,c=(descriptor(frames[j]) for j in (l,i,r))
        if a is not None and b is not None and c is not None and min(float(a@b),float(b@c),float(a@c))>=.96:result[i]=values[l]
    return result
