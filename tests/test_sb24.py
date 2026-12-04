import shutil, subprocess
from pathlib import Path
import pytest
from core.edit_model import Segment
from core.kill_scan import windows
from core.smart_transition import suggest_transitions
from engine.export_video import export_segments,probe_video,_sizes
from engine.export_options import ExportOptions
from effects import TRANSITIONS

def test_settings():
    assert windows([(2000,0,1)],5000,500,1500)==[(1500,3500)]
    assert _sizes({'fps':30},'1080p60')==(1920,1080,30)
    assert len(TRANSITIONS)==20
    c=[Segment(0,2000),Segment(3000,5000),Segment(6000,8000)]
    x=suggest_transitions(c,[.9]*100,8000,'Hızlı Kill')
    assert all(clip.transition=="cut" for clip in x)
    assert [(clip.start,clip.end) for clip in x]==[(clip.start,clip.end) for clip in c]

@pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),reason='FFmpeg gerekli')
def test_real_vertical_and_zoom(tmp_path):
    src=tmp_path/'source.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=12:duration=1.2','-c:v','libx264','-threads','2',str(src)],check=True)
    out=tmp_path/'out.mp4'
    export_segments(src,[Segment(0,1000,motion='zoom_in')],out,options=ExportOptions(profile='vertical',encoder='cpu'))
    m=probe_video(out);assert (m['width'],m['height'],m['fps'])==(1080,1920,12)

@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='FFmpeg gerekli')
@pytest.mark.parametrize('effect',['flash','punch','shake','glitch','vignette'])
def test_effect_export(tmp_path,effect):
    src=tmp_path/'source.mp4';out=tmp_path/'out.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=24:duration=1.2','-c:v','libx264','-threads','2',str(src)],check=True)
    export_segments(src,[Segment(0,1000,effect=effect)],out,options=ExportOptions(encoder='cpu'))
    assert probe_video(out)['duration_ms']>=900
