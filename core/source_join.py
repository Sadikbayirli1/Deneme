"""Append-only source assembly for the existing single-source time model.
Original inputs are never modified; SDR working media is stored persistently.
"""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from uuid import uuid4
from core.edit_model import Segment
from engine.export_video import probe_video, resolve_tool, _execute


def append_media(source, paths, directory, *, cancel=None, progress=None):
    paths=[str(Path(p).resolve()) for p in [source,*paths]]
    signatures=[(Path(p).stat().st_size,Path(p).stat().st_mtime_ns) for p in paths]
    metas=[probe_video(p) for p in paths]
    base=metas[0]; rate=Fraction(base['fps']).limit_denominator(1001); f=float(rate)
    w,h=base['width'],base['height']
    if w%2 or h%2:raise ValueError('Çoklu video için çift piksel boyutu gerekli.')
    if any(m.get('pix_fmt','') not in ('yuv420p','yuvj420p') for m in metas):raise ValueError('Çoklu kaynak için 8-bit YUV420 video gerekli; kaynak korunuyor.')
    if any(m.get('rotation',0) for m in metas):raise ValueError('Döndürülmüş kaynak henüz desteklenmiyor.')
    if any(m['color_transfer'] in ('smpte2084','arib-std-b67') for m in metas):
        raise ValueError('HDR kaynak birleştirme henüz desteklenmiyor; mevcut proje korunuyor.')
    # Do not silently shrink a higher resolution or discard frames of a faster source.
    if any(m['width']!=w or m['height']!=h or abs(m['fps']-f)>.05 for m in metas):
        raise ValueError('Eklenen videoların çözünürlüğü ve kare hızı aynı olmalı. Kaynak kalite kaybını önlemek için farklı profiller birleştirilmiyor.')
    frames=[max(1,round(m['duration_ms']*f/1000)) for m in metas]
    offsets=[]; n=0
    for count in frames:
        n+=count;offsets.append(round(n*1000/f))
    if abs(offsets[0]-base['duration_ms'])>max(2,round(500/f)+1):raise ValueError('Kaynak zamanlaması uyumsuz.')
    ff=resolve_tool('ffmpeg')
    if not ff:raise RuntimeError('FFmpeg bulunamadı.')
    root=Path(directory);root.mkdir(parents=True,exist_ok=True)
    dst=root/f'SB_{uuid4().hex}.mkv';partial=dst.with_suffix('.partial.mkv')
    cmd=[ff,'-hide_banner','-loglevel','error','-n']
    for p in paths:cmd+=['-noautorotate','-i',p]
    g=[]
    for i,(m,count) in enumerate(zip(metas,frames)):
        seconds=count/f
        g.append(f'[{i}:v]setpts=PTS-STARTPTS,fps={rate},format=yuv420p,setsar=1,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={count},setpts=PTS-STARTPTS[v{i}]')
        a=f'[{i}:a:0]aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo,apad' if m['has_audio'] else 'anullsrc=r=48000:cl=stereo'
        g.append(f'{a},atrim=duration={seconds:.9f},asetpts=PTS-STARTPTS[a{i}]')
    g.append(''.join(f'[v{i}][a{i}]' for i in range(len(paths)))+f'concat=n={len(paths)}:v=1:a=1[v][a]')
    cmd+=['-filter_complex',';'.join(g),'-map','[v]','-map','[a]','-c:v','libx264','-preset','ultrafast','-crf','0','-pix_fmt','yuv420p','-threads','4','-c:a','pcm_s16le','-r',str(rate),'-fps_mode','cfr',str(partial)]
    try:
        rc,err=_execute(cmd,cancel=cancel,progress=progress,duration_ms=offsets[-1],timeout=14400)
        if rc:raise RuntimeError('Çalışma kaynağı oluşturulamadı: '+err)
        meta=probe_video(partial)
        if abs(meta['duration_ms']-offsets[-1])>max(50,round(2000/f)):raise RuntimeError('Birleştirme süresi doğrulanamadı.')
        if cancel and cancel():raise InterruptedError('Video ekleme iptal edildi.')
        if signatures!=[(Path(p).stat().st_size,Path(p).stat().st_mtime_ns) for p in paths]:raise RuntimeError('Kaynak işlem sırasında değişti; önceki proje korunuyor.')
        partial.rename(dst)
        return str(dst),meta,offsets
    finally:partial.unlink(missing_ok=True)


def extend_edit(model, start, end, boundaries=()):
    if start<model.total-50 or end-start<100:raise ValueError('Yeni video aralığı geçersiz.')
    if len(model.clips)+len(boundaries)+1>1000:raise ValueError('Klip sınırı aşıldı.')
    old=deepcopy(model.clips)
    if old:old[-1].transition='cut'
    points=[start,*[b for b in boundaries if start<b<end],end]
    clips=old+[Segment(a,b) for a,b in zip(points,points[1:]) if b-a>=100]
    for c in clips:c.validate(end)
    model.total=end
    model._change(clips,len(old))
    return clips
