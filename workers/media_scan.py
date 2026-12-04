"""Background media thumbnails, real waveform, and silence detection."""
from __future__ import annotations
import array
import re
import subprocess
from PySide6.QtCore import QThread,Signal
from engine.export_video import resolve_tool

class MediaScan(QThread):
    thumbnail=Signal(int,bytes)
    waveform=Signal(list)
    finished_notice=Signal(str)

    def __init__(self,path,duration_ms,has_audio,parent=None):
        super().__init__(parent)
        self.path=path;self.duration_ms=duration_ms;self.has_audio=has_audio
        self.stopped=False;self.process=None

    def cancel(self):
        self.stopped=True
        if self.process and self.process.poll() is None:self.process.kill()

    def run(self):
        ffmpeg=resolve_tool('ffmpeg')
        if not ffmpeg:return
        try:
            n=min(160,max(12,round(self.duration_ms/3000)))
            positions=[self.duration_ms*(i+0.5)/n/1000 for i in range(n)]
            for i,sec in enumerate(positions):
                if self.stopped:return
                self.process=subprocess.Popen([ffmpeg,'-hide_banner','-loglevel','error',
                  '-ss',f'{sec:.3f}','-i',self.path,'-frames:v','1',
                  '-vf','scale=180:104:force_original_aspect_ratio=decrease',
                  '-f','image2pipe','-vcodec','mjpeg','pipe:1'],stdout=subprocess.PIPE,
                  stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                try:
                    img,_=self.process.communicate(timeout=15)
                    if img and not self.stopped:self.thumbnail.emit(i,img)
                except subprocess.TimeoutExpired:
                    self.process.kill();self.process.wait()
                finally:self.process=None
            if not self.has_audio or self.stopped:return
            # 200 Hz analysis keeps a 2-hour video below 3 MB; truly sampled waveform.
            self.process=subprocess.Popen([ffmpeg,'-hide_banner','-loglevel','error','-i',self.path,
                  '-vn','-ac','1','-ar','200','-f','s16le','pipe:1'],
                  stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                  creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            bins=min(20000,max(500,round(self.duration_ms/100)));energy=[0]*bins;count=0
            total=max(1,round(self.duration_ms*0.2))
            while not self.stopped:
                data=self.process.stdout.read(8192)
                if not data:break
                a=array.array('h');a.frombytes(data[:len(data)//2*2])
                for value in a:
                    index=min(bins-1,count*bins//total)
                    energy[index]=max(energy[index],abs(value))
                    count+=1
            if self.stopped:
                self.process.kill();self.process.wait();return
            self.process.wait(timeout=15)
            self.process=None
            peak=max(1,max(energy))
            self.waveform.emit([round(value/peak,3) for value in energy])
        except (OSError,ValueError,subprocess.TimeoutExpired):
            self.finished_notice.emit('Küçük resim / ses dalgası üretilemedi; montaj yine çalışır.')
        finally:
            if self.process and self.process.poll() is None:self.process.kill();self.process.wait()
            self.process=None

class SilenceScan(QThread):
    found=Signal(list)
    failed=Signal(str)

    def __init__(self,path,duration_ms,parent=None,threshold=-32,min_seconds=.65):
        super().__init__(parent)
        self.path=path;self.duration_ms=duration_ms;self.stopped=False;self.process=None;self.threshold=threshold;self.min_seconds=min_seconds

    def cancel(self):
        self.stopped=True
        if self.process and self.process.poll() is None:self.process.kill()

    def run(self):
        ffmpeg=resolve_tool('ffmpeg')
        if not ffmpeg:self.failed.emit('FFmpeg bulunamadı.');return
        try:
            cmd=[ffmpeg,'-hide_banner','-nostats','-i',self.path,'-map','0:a:0','-vn','-sn','-dn','-af',
                 f'silencedetect=n={self.threshold}dB:d={self.min_seconds}','-vn','-f','null','-']
            self.process=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                 creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            # FFmpeg silence events are in stderr, so consume while decoding.
            starts=[];spans=[]
            for raw in self.process.stderr:
                if self.stopped:break
                line=raw.decode('utf-8','replace')
                start=re.search(r'silence_start:\s*([0-9.]+)',line)
                end=re.search(r'silence_end:\s*([0-9.]+)',line)
                if start:starts.append(float(start.group(1)))
                if end and starts:
                    spans.append((starts.pop(0),float(end.group(1))))
            if self.stopped:
                self.process.kill();self.process.wait();return
            self.process.wait(timeout=20)
            if self.process.returncode:self.failed.emit('Sessizlik analizi başarısız. Videonun ses akışını kontrol et.');return
            if starts:spans.append((starts[0],self.duration_ms/1000))
            self.found.emit(spans)
        except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
            self.failed.emit('Sessizlik taraması başlatılamadı: '+str(exc)[:200])
        finally:
            if self.process and self.process.poll() is None:self.process.kill();self.process.wait()
            self.process=None
