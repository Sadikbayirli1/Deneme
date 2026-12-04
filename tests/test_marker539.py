import hashlib
import importlib.util
import shutil
import subprocess
import sys
import types
from pathlib import Path
import pytest
from core.marker_stage import MarkerStage
from core.edit_model import EditModel
from core.kill_scan import tesseract_path


def test_marker_queue_only_confirmed_plus_one_no_duplicates():
    s=MarkerStage(10000)
    s.ingest(2000,[(500,0,1),(1000,1,1),(1200,1,3),(1500,3,2)])
    s.ingest(4000,[(500,0,1),(2500,3,4),(3500,100,101)])
    assert s.step()==(500,0,1)
    assert s.step()==(2500,3,4)
    assert s.step() is None and not s.ready
    s.finish([(500,0,1),(2500,3,4)])
    assert s.ready and s.frontier==10000 and len(s.marks)==2


def test_pause_and_finish_wait_for_display():
    s=MarkerStage(5000);s.paused=True
    s.finish([(1000,9,10),(2000,10,11)])
    assert not s.ready and s.step() is None and s.marks==[]
    s.paused=False
    assert s.step()==(1000,9,10) and not s.ready
    assert s.step()==(2000,10,11) and s.ready


def test_source_time_marking_does_not_modify_existing_edit():
    m=EditModel();m.load(10000);before=m.snapshot()
    s=MarkerStage(m.total);s.finish([(1500,0,1),(8500,1,2)])
    while not s.ready:s.step()
    assert m.snapshot()==before and [t for t,_,_ in s.marks]==[1500,8500]


def load_worker(monkeypatch):
    class Signal:
        def __init__(self,*args):self.values=[]
        def emit(self,*values):self.values.append(values)
    class QThread:
        def __init__(self,*args):pass
    qt=types.ModuleType('PySide6.QtCore');qt.QThread=QThread;qt.Signal=Signal
    monkeypatch.setitem(sys.modules,'PySide6.QtCore',qt)
    spec=importlib.util.spec_from_file_location('marker_worker_test','workers/kill_scan.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod


def test_marker_mode_requires_region(monkeypatch):
    mod=load_worker(monkeypatch)
    monkeypatch.setattr(mod,'resolve_tool',lambda _: 'ffmpeg')
    monkeypatch.setattr(mod,'tesseract_path',lambda: 'tesseract')
    worker=mod.KillScan('unused',{},None,markers_only=True)
    worker.run();assert worker.failed.values and not worker.found.values and not worker.context_ready.values


@pytest.mark.skipif(not shutil.which('ffmpeg') or not tesseract_path(),reason='FFmpeg ve Tesseract gerekli')
def test_real_video_marks_only_verified_counter_changes(tmp_path,monkeypatch):
    from PIL import Image,ImageDraw,ImageFont
    from engine.export_video import probe_video
    font=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
    if not font.exists():pytest.skip('Test fontu yok')
    f=ImageFont.truetype(str(font),48)
    values=[0]*8+[1]*8+[2]*8+[None]*8+[0]*8+[2]*8+[3]*8+[7]*16+[8]*8
    raw=bytearray()
    for n in values:
        im=Image.new('L',(112,64),20)
        if n is not None:ImageDraw.Draw(im).text((56,32),str(n),font=f,fill=240,anchor='mm')
        raw.extend(im.tobytes())
    path=tmp_path/'counter.mp4'
    subprocess.run([shutil.which('ffmpeg'),'-v','error','-f','rawvideo','-pix_fmt','gray','-s','112x64','-r','8','-i','pipe:0','-an','-c:v','libx264','-crf','10','-threads','2','-pix_fmt','yuv420p',str(path)],input=bytes(raw),check=True)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    mod=load_worker(monkeypatch)
    worker=mod.KillScan(str(path),probe_video(path),[0,0,1,1],markers_only=True)
    worker.run()
    assert not worker.failed.values
    events=worker.found.values[-1][0]
    assert [(a,b) for _,a,b in events]==[(0,1),(1,2),(2,3),(7,8)],events
    stage=MarkerStage(probe_video(path)['duration_ms'])
    for t,batch in worker.marker_batch.values:stage.ingest(t,batch)
    stage.finish(events)
    while not stage.ready:stage.step()
    assert stage.marks==events and len(worker.marker_batch.values)>=2
    assert not worker.context_ready.values and not worker.beats_ready.values
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
