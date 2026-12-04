import shutil, subprocess
from core.edit_model import Segment,EditModel
from core.playback_flow import can_continue,smooth_existing
from core.auto_director import build_plan,validate_settings,Signals
from engine.export_options import ExportOptions
from engine.export_video import export_segments,probe_video
import pytest

def test_contiguous_boundary_no_seek():
    a=Segment(0,1000);b=Segment(1000,2000)
    assert can_continue(a,b,1033)
    assert not can_continue(a,Segment(1500,3000),1600)
    assert not can_continue(a,b,2000)

def test_default_flow_no_speed_or_disruptive_effect():
    s=Signals(motion=[.09]*120,light=[.5]*120,color=[.4]*120,audio=[.3]*120)
    for style in ('Hızlı Kill','Sinematik','Ritimli'):
        p=build_plan(30000,[(5000,0,1),(15000,1,2),(24000,2,3)],s,validate_settings({'style':style}))
        assert all(c.speed==1 and c.transition=='cut' and c.motion=='none' and c.effect not in ('flash','punch','shake','glitch') for c in p.clips)
        assert p.events==3

def test_repair_keeps_source_intervals_and_undo():
    m=EditModel();m.load(10000)
    original=[Segment(100,1000,speed=.8,transition='zoomin',effect='punch',color_effect='vivid'),Segment(1000,2000,speed=.9,transition='fadeblack'),Segment(5000,7000)]
    m._change(original,0);fixed=smooth_existing(m.clips);assert [(c.start,c.end) for c in fixed]==[(c.start,c.end) for c in original]
    assert fixed[0].effect=='vivid' and fixed[0].transition=='cut' and fixed[1].transition=='cut'
    assert all(c.speed==1 for c in fixed);m._change(fixed,0);assert m.undo() and m.clips==original

@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='FFmpeg required')
def test_moving_frames_across_real_transition(tmp_path):
    import numpy as np
    src=tmp_path/'source.mp4';out=tmp_path/'result.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=30:duration=5','-c:v','libx264','-threads','2',str(src)],check=True)
    export_segments(src,[Segment(0,1800,transition='fade',transition_ms=200),Segment(2800,4600)],out,options=ExportOptions(encoder='cpu'))
    raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-pix_fmt','gray','-f','rawvideo','-'])
    frames=np.frombuffer(raw,dtype=np.uint8).reshape(-1,90,160).astype(np.int16)
    assert len(frames)==102
    motion=np.mean(np.abs(np.diff(frames,axis=0)),axis=(1,2))
    # Check frames around the overlap and just after it, not only file metadata.
    assert min(motion[45:57])>.1
    assert probe_video(out)['fps']==30

@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='FFmpeg required')
def test_proxy_preserves_source_fps(tmp_path):
    src=tmp_path/'source.mp4';out=tmp_path/'proxy.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=60:duration=1','-c:v','libx264','-threads','2',str(src)],check=True)
    export_segments(src,[Segment(0,900)],out,options=ExportOptions(encoder='cpu',profile='proxy'))
    assert probe_video(out)['fps']==60
