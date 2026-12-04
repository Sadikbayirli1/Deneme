import shutil,subprocess, math
from array import array
import pytest
from core.edit_model import EditModel, Segment
from core.timeline_edit import insertion_slot,insertion_target,music_bounds,edit_music
from engine.export_options import ExportOptions
from engine.export_video import export_segments,probe_audio_duration

def test_drag_insertion_and_undo():
    m=EditModel();m.load(6000);m.split(0,2000);m.split(1,4000)
    slot=insertion_slot(m.clips,5999);assert slot==3
    assert m.reorder(0,insertion_target(0,slot,3));assert [c.start for c in m.clips]==[2000,4000,0]
    assert m.undo();assert [c.start for c in m.clips]==[0,2000,4000]
    assert insertion_target(2,insertion_slot(m.clips,0),3)==0
    assert insertion_target(1,2,3)==1

def test_music_bounds_and_drag():
    o=ExportOptions(music_offset_ms=1000,music_source_ms=500,music_length_ms=2000)
    assert music_bounds(o,5000,6000)==(1000,3000)
    assert edit_music('move',1500,1000,500,2000,5000,6000)==(2500,500,2000)
    assert edit_music('left',400,1000,500,2000,5000,6000)==(1400,900,1600)
    assert edit_music('left',-900,1000,500,2000,5000,6000)==(500,0,2500)
    assert edit_music('right',-500,1000,500,2000,5000,6000)==(1000,500,1500)
    assert music_bounds(o,5000,1500)==(1000,1500)

@pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),reason='FFmpeg gerekli')
def test_real_music_placement_and_trim(tmp_path):
    src=tmp_path/'src.mp4';music=tmp_path/'tone.wav';out=tmp_path/'out.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=12:duration=3','-c:v','libx264','-threads','2',str(src)],check=True)
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','sine=frequency=440:duration=1',str(music)],check=True)
    assert probe_audio_duration(music)==1000
    opts=ExportOptions(encoder='cpu',music_path=str(music),music_offset_ms=1000,music_source_ms=200,music_length_ms=500,music_volume=.8,duck_music=True)
    export_segments(src,[Segment(0,2900)],out,options=opts)
    raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-vn','-ar','8000','-ac','1','-f','s16le','-'])
    samples=array('h');samples.frombytes(raw)
    def rms(a,b):
        part=samples[round(a*8000):round(b*8000)];return math.sqrt(sum(x*x for x in part)/len(part))
    assert rms(1.15,1.4)>100
    assert rms(.2,.7)<30 and rms(1.9,2.6)<30
