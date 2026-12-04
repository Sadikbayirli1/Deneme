"""Testable, non-destructive FFmpeg export pipeline for PUBG Editor Studio.

All destinations are created EXCLUSIVELY; originals are never rewritten.
Temp files are created next to destination and deleted on cancel/failure.
"""
from __future__ import annotations
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from fractions import Fraction
from pathlib import Path

from core.edit_model import Segment
from core.safety_tools import safe_output
from engine.export_options import ExportOptions, nvenc_available, video_filter
from effects import EFFECTS, TRANSITIONS


def resolve_tool(name):
    name = str(name)
    if Path(name).is_file(): return str(Path(name).resolve())
    binary = name + '.exe' if os.name == 'nt' and not name.lower().endswith('.exe') else name
    if getattr(sys,'frozen',False):
        for base in (Path(getattr(sys,'_MEIPASS',Path(sys.executable).parent)),Path(sys.executable).parent):
            candidate = base / binary
            if candidate.is_file(): return str(candidate)
    found=shutil.which(name)
    if found:return found
    if os.name=='nt':
        for base in ('C:/ffmpeg/bin',str(Path.home()/'ffmpeg'/'bin')):
            candidate=Path(base)/binary
            if candidate.is_file():return str(candidate)
    return None


def probe_video(path, ffprobe='ffprobe'):
    exe=resolve_tool(ffprobe)
    if not exe:raise RuntimeError('FFprobe bulunamadı. FFmpeg paketini kurup PATH içine ekle.')
    result=subprocess.run([exe,'-v','error','-show_streams','-show_format','-of','json',str(path)],
                          capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:raise ValueError('Video bilgisi okunamadı: '+result.stderr[-450:])
    data=json.loads(result.stdout)
    video=next((s for s in data.get('streams',[]) if s.get('codec_type')=='video'),None)
    if not video:raise ValueError('Dosyada görüntü akışı yok.')
    duration=float(data.get('format',{}).get('duration') or video.get('duration') or 0)
    if not math.isfinite(duration) or duration<=0:raise ValueError('Video süresi okunamadı.')
    width,height=int(video.get('width',0)),int(video.get('height',0))
    if width<2 or height<2:raise ValueError('Video çözünürlüğü geçersiz.')
    try:
        fps=float(Fraction(video.get('avg_frame_rate') or video.get('r_frame_rate') or '30'))
        if not 1<=fps<=240:fps=30
    except (ValueError,ZeroDivisionError):fps=30
    try:vduration=float(video.get('duration') or duration)
    except (TypeError,ValueError):vduration=duration
    if not math.isfinite(vduration) or vduration<=0:vduration=duration
    return {'duration_ms':round(duration*1000),'width':width,'height':height,'fps':fps,
            'video_duration_ms':round(vduration*1000),'pix_fmt':video.get('pix_fmt',''),'rotation':next((s.get('rotation',0) for s in video.get('side_data_list',[]) if 'rotation' in s),0),'color_transfer':video.get('color_transfer',''),'color_space':video.get('color_space',''),'color_primaries':video.get('color_primaries',''),'has_audio':any(s.get('codec_type')=='audio' for s in data.get('streams',[]))}


def probe_audio_duration(path,ffprobe='ffprobe'):
    exe=resolve_tool(ffprobe)
    if not exe:raise RuntimeError('FFprobe bulunamadı.')
    result=subprocess.run([exe,'-v','error','-show_streams','-show_format','-of','json',str(path)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:raise ValueError('Ses dosyası okunamadı.')
    data=json.loads(result.stdout);audio=next((v for v in data.get('streams',[]) if v.get('codec_type')=='audio'),None)
    if not audio:raise ValueError('Dosyada ses akışı bulunamadı.')
    try:duration=float(audio.get('duration') or data.get('format',{}).get('duration') or 0)
    except (ValueError,TypeError):duration=float(data.get('format',{}).get('duration') or 0)
    if not math.isfinite(duration) or duration<=0:raise ValueError('Ses süresi okunamadı.')
    return round(duration*1000)


def video_duration(path,ffprobe='ffprobe'):
    return probe_video(path,ffprobe)['duration_ms']/1000


def has_audio(path,ffprobe='ffprobe'):
    return probe_video(path,ffprobe)['has_audio']


def source_fps(path,ffprobe='ffprobe'):
    fps=probe_video(path,ffprobe)['fps']
    return str(Fraction(fps).limit_denominator(1001)),1000/fps


def _execute(cmd, *, cancel=None, timeout=1200, progress=None, duration_ms=0, cwd=None):
    """Read pipe asynchronously so cancel does not hang when FFmpeg stalls."""
    command = list(cmd)
    command[1:1] = ['-filter_threads','2','-filter_complex_threads','2']
    if progress and duration_ms:
        command[1:1] = ['-progress','pipe:1','-nostats']
    with tempfile.TemporaryFile(mode='w+t',encoding='utf-8') as stderr:
        proc=subprocess.Popen(command,stdout=subprocess.PIPE if progress and duration_ms else subprocess.DEVNULL,
                              stderr=stderr,cwd=cwd,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        reader=None
        if proc.stdout:
            def consume():
                for raw in iter(proc.stdout.readline,b''):
                    line=raw.decode('utf-8','replace').strip()
                    if line.startswith(('out_time_us=','out_time_ms=')):
                        try:
                            microseconds=int(line.partition('=')[2]); progress(min(100,max(0,round(microseconds/(duration_ms*1000)*100))))
                        except (ValueError,TypeError):pass
            reader=threading.Thread(target=consume,daemon=True)
            reader.start()
        start=time.monotonic()
        try:
            while proc.poll() is None:
                if cancel and cancel():
                    proc.kill();proc.wait(timeout=8)
                    raise InterruptedError('Kullanıcı dışa aktarmayı durdurdu.')
                if time.monotonic()-start>timeout:
                    proc.kill();proc.wait(timeout=8)
                    raise TimeoutError('FFmpeg işlemi zaman aşımına uğradı.')
                time.sleep(.07)
            if reader:reader.join(timeout=3)
            stderr.seek(0)
            return proc.returncode,stderr.read()[-2300:]
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            if proc.stdout:proc.stdout.close()


def _atempo_filters(speed):
    """Handle slow 0.25x and fast rates without unsupported FFmpeg atempo values."""
    filters=[]
    while speed<0.5:
        filters.append('atempo=0.5');speed/=0.5
    while speed>2.0:
        filters.append('atempo=2.0');speed/=2.0
    filters.append(f'atempo={speed:.4f}')
    return ','.join(filters)


def _sizes(meta,profile):
    if profile=='1080p60':return 1920,1080,min(60,max(1,round(meta['fps'])))
    if profile in ('vertical','tiktok','reels'):return 1080,1920,min(60,max(1,round(meta['fps'])))
    if profile=='1440p':return 2560,1440,min(60,max(1,round(meta['fps'])))
    if profile=='4k':return 3840,2160,min(60,max(1,round(meta['fps'])))
    if profile=='proxy720':return 1280,720,min(60,max(1,round(meta['fps'])))
    if profile=='proxy720_vertical':return 720,1280,min(60,max(1,round(meta['fps'])))
    if profile=='proxy':return 640,360,min(60,max(1,round(meta['fps'])))
    if profile=='proxy_vertical':return 360,640,min(60,max(1,round(meta['fps'])))
    return meta['width']-meta['width']%2,meta['height']-meta['height']%2,max(1,min(240,round(meta['fps'])))


def _intro_image(path,title,w,h):
    try:
        from PIL import Image,ImageDraw,ImageFont
    except ImportError as exc:
        raise RuntimeError('Başlık animasyonu için Pillow kur: pip install Pillow') from exc
    im=Image.new('RGB',(w,h),'#0b1121');d=ImageDraw.Draw(im)
    for y in range(h):
        t=y/max(1,h-1)
        d.line([(0,y),(w,y)],fill=(round(11+7*t),round(17+14*t),round(33+25*t)))
    d.rectangle((int(w*.075),int(h*.18),int(w*.083),int(h*.82)),fill='#2ed7b8')
    fonts=[r'C:\Windows\Fonts\segoeuib.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
    font=None
    for p in fonts:
        if Path(p).is_file():
            try:font=ImageFont.truetype(p,max(18,int(min(w/13,h/6)))) ;break
            except OSError:pass
    if font is None:font=ImageFont.load_default()
    words=title.strip().split();lines=[];line=''
    for word in words:
        candidate=(line+' '+word).strip()
        if line and d.textbbox((0,0),candidate,font=font)[2]>w*.75:
            lines.append(line);line=word
        else:line=candidate
    if line:lines.append(line)
    lines=lines[:5]
    line_h=max(24,int(min(w/13,h/6)*1.22))
    y=h//2-len(lines)*line_h//2
    for line in lines:
        d.text((w*.12,y),line,font=font,fill='#f4f7ff');y+=line_h
    im.save(path)


def _exclusive_publish(source:Path,dest:Path):
    """Never overwrite a video even if destination appeared mid-render."""
    try:
        os.link(source,dest)
    except FileExistsError:
        raise FileExistsError('MP4 dosyası işlem sırasında oluşturulmuş; üzerine yazılmadı.')
    except OSError:
        # On filesystems not supporting hard links, exclusive create and copy.
        try:
            with open(dest,'xb') as handle, open(source,'rb') as item:
                shutil.copyfileobj(item,handle,1024*1024)
                handle.flush();os.fsync(handle.fileno())
        except FileExistsError:raise FileExistsError('MP4 hedefi zaten var; üzerine yazılmadı.')
        except Exception:
            dest.unlink(missing_ok=True)
            raise


def export_segments(source,clips,output,ffmpeg='ffmpeg',ffprobe='ffprobe',progress=None,cancel=None,options=None):
    from engine.single_pass import export
    return export(source,clips,output,ffmpeg,ffprobe,progress,cancel,options)
