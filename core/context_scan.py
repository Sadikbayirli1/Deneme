"""Low-resolution motion, light, color and audio sampling, with bounded memory."""
import array, math, subprocess
import numpy as np
from core.auto_director import Signals
W,H=64,36
FLAGS=getattr(subprocess,'CREATE_NO_WINDOW',0)

def scan_context(path,ffmpeg,has_audio=True,cancel=lambda:False,process=lambda p:None,progress=lambda msg:None,duration_ms=0):
    s=Signals();prev=None
    def read(args,size,callback):
        p=subprocess.Popen([ffmpeg,'-v','error','-threads','2','-i',str(path),*args],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=FLAGS);process(p)
        try:
            while not cancel():
                raw=p.stdout.read(size)
                if len(raw)!=size:break
                callback(raw)
            if not cancel() and p.wait(timeout=15):raise RuntimeError('Bağlam analizi başarısız.')
        finally:
            if p.poll() is None:p.kill();p.wait()
            process(None)
    def frame(raw):
        nonlocal prev
        # Same sampling grid and weights, vectorized; no Python loop over pixels.
        img=np.frombuffer(raw,dtype=np.uint8).reshape(H,W,3)[5:H-4,5:W-5].astype(np.float32)
        lum=(img[:,:,0]*77+img[:,:,1]*150+img[:,:,2]*29)/65280
        sat=(img.max(axis=2)-img.min(axis=2))/255
        if prev is not None:
            diff=np.abs(lum-prev);weight=float(diff.sum());cols=np.arange(5,W-5,dtype=np.float32)/W
            s.motion_x.append(float((diff*cols).sum()/weight) if weight>.01 else .5);s.motion.append(float(diff.mean()))
        else:s.motion_x.append(.5);s.motion.append(0.)
        s.light.append(float(lum.mean()));s.color.append(float(sat.mean()));prev=lum
        if duration_ms and len(s.motion)%32==0:progress(f'Görüntü analizi · %{min(90,65+round(25*len(s.motion)*250/duration_ms))}')
    progress('Görüntü hareketi, ışık ve renk · %65')
    read(['-an','-sn','-dn','-vf','fps=4,scale=64:36,format=rgb24','-f','rawvideo','-pix_fmt','rgb24','pipe:1'],W*H*3,frame)
    if has_audio and not cancel():
        progress('Ses yoğunluğu ve sessizlik · %90')
        def audio(raw):
            a=np.frombuffer(raw,dtype='<i2').astype(np.float32);s.audio.append(float(np.sqrt(np.mean(a*a))/32768))
            if duration_ms and len(s.audio)%128==0:progress(f'Ses analizi · %{min(98,90+round(8*len(s.audio)*250/duration_ms))}')
        read(['-vn','-sn','-dn','-ac','1','-ar','2000','-f','s16le','pipe:1'],1000,audio)
    return s
