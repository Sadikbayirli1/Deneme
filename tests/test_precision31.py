import shutil, subprocess
import pytest
from core.precision_edit import PreviewMap,refine_boundaries,quiet_gap_guard
from core.edit_model import Segment
from core.auto_director import Signals,validate_settings
from core.auto_team import DirectorSession,TASKS
from engine.export_options import ExportOptions
from engine.export_video import export_segments,probe_video


def test_proxy_coordinates_with_overlap_and_fractional_fps():
    clips=[Segment(0,3000,transition='fade',transition_ms=250),Segment(10000,13000),Segment(15000,17000)]
    m=PreviewMap(clips,30000/1001)
    assert m.edit_total==8000
    assert abs(m.render_total-7750)<50
    assert m.to_render(0)==0 and m.to_render(8000)==m.render_total
    for t in (500,1000,3500,5000,6500,7900):assert abs(m.to_edit(m.to_render(t))-t)<=2
    assert m.to_edit(m.render_total)==8000


def test_precision_cut_uses_signal_and_retains_kill():
    s=Signals(motion=[0.01]*40,audio=[0.01]*40)
    s.motion[9:11]=[.3,.3];s.audio[9:11]=[.5,.5]
    # Start at 2500; event at 4000. Low motion/audio at 3000.
    c=Segment(2500,6000,event_ms=4000);out,changes=refine_boundaries([c],s,[4000])
    assert changes and 2500<out[0].start<=3000 and out[0].end>=5000
    assert c.start==2500 and c.end==6000


def test_guard_protects_sound_near_boundary_not_only_one_sample():
    s=Signals(motion=[.01]*80,audio=[.01]*80)
    a,b=Segment(2000,5000,transition='fade'),Segment(10000,13000)
    assert quiet_gap_guard(s,a,b)
    s.audio[18]=.6
    # at 4999 window includes sample 18 only if 4749 floors to 18.
    assert not quiet_gap_guard(s,a,b)


def test_new_tasks_are_individually_switchable():
    s=Signals(motion=[.03]*120,light=[.5]*120,color=[.3]*120,audio=[.1]*120)
    r=DirectorSession(30000,[(5000,0,1),(15000,1,2)],s,validate_settings({'disabled_tasks':['precision','seam']}),[Segment(0,30000)],ExportOptions()).run()
    assert len(TASKS)==42 and len(r.log)==42
    assert {x['key'] for x in r.log if x['status']=='Atlandı'}=={'precision','seam'}
    assert all(any(c.start<=t<c.end for c in r.clips) for t in r.times)


@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='FFmpeg gerekli')
def test_contiguous_proxy_across_multiple_cut_and_transition(tmp_path):
    import numpy as np
    src=tmp_path/'source.mp4';out=tmp_path/'proxy.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=30:duration=9','-f','lavfi','-i','sine=frequency=300:duration=9','-c:v','libx264','-threads','2','-c:a','aac','-shortest',str(src)],check=True)
    clips=[Segment(0,2000,transition='fade',transition_ms=200),Segment(3000,5000),Segment(6000,8000)]
    m=PreviewMap(clips,30)
    export_segments(src,clips,out,options=ExportOptions(encoder='cpu',profile='proxy',quality=24))
    meta=probe_video(out);assert meta['fps']==30 and abs(meta['duration_ms']-m.render_total)<60
    raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-vf','scale=160:90','-pix_fmt','gray','-f','rawvideo','-'])
    frames=np.frombuffer(raw,dtype=np.uint8).reshape(-1,90,160).astype(np.int16)
    diffs=np.mean(np.abs(np.diff(frames,axis=0)),axis=(1,2))
    for center in (54,114):assert min(diffs[center-3:center+4])>.1
