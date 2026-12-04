"""Select only user-provided, rights-cleared tracks from an opt-in local folder."""
from pathlib import Path
from statistics import median
import math, subprocess
from array import array
from core.rhythm import detect_onsets

def choose_music(folder,ffmpeg,style,cancel=lambda:False):
    if not folder or not Path(folder).is_dir():return '',[]
    target={'Hızlı Kill':135,'Sinematik':85,'Ritimli':120}.get(style,115);rank=[]
    for p in sorted(Path(folder).iterdir())[:100]:
        if cancel():return '',[]
        if p.suffix.lower() not in ('.mp3','.wav','.flac','.ogg','.m4a') or not p.is_file():continue
        try:
            r=subprocess.run([ffmpeg,'-v','error','-i',str(p),'-t','20','-vn','-ac','1','-ar','8000','-f','s16le','-'],capture_output=True,timeout=12)
            if r.returncode or not r.stdout:continue
            a=array('h');a.frombytes(r.stdout[:len(r.stdout)//2*2]);beats=detect_onsets(a)
            gaps=[b-a for a,b in zip(beats,beats[1:]) if 250<=b-a<=1000]
            bpm=60000/median(gaps) if gaps else 0
            energy=math.sqrt(sum(x*x for x in a)/len(a))/32768
            if energy<.003:continue
            score=abs(bpm-target) if bpm else 100
            rank.append((score,str(p)))
        except (OSError,ValueError,subprocess.TimeoutExpired):continue
    if not rank:return '',[]
    from core.rhythm import scan_music
    path=min(rank)[1];return path,scan_music(path,ffmpeg)
