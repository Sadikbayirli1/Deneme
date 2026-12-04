import shutil, subprocess
import numpy as np
import pytest
from core.death_filter import W,H,validate_template,_descriptor,score,matches_to_intervals,trim_deaths,capture_template,scan_deaths
from core.kill_scan import bridge_verified_gaps
from core.auto_director import Signals,validate_settings,serialize_analysis,restore_analysis
from core.auto_team import DirectorSession
from core.edit_model import Segment
from engine.export_options import ExportOptions

def raw_pattern():
    a=np.zeros((H,W),dtype=np.uint8)+35
    a[10:45,12:18]=220;a[10:16,12:80]=220;a[30:36,12:60]=220
    return a.tobytes()

def test_template_and_persistence():
    raw=raw_pattern();ref=_descriptor(raw);assert score(raw,ref)>.99
    assert score(bytes(W*H),ref)==0
    assert matches_to_intervals([0,.98,.98,0,.98,.98,.98,0],2000)==[(1000,1750)]
    with pytest.raises(ValueError):validate_template({'region':[0,0,1,1],'gray':bytes(W*H).hex()})

def test_guard_and_death_cut():
    source=[Segment(3000,7000,event_ms=5000)]
    clips,removed,conflicts=trim_deaths(source,[(5500,7500)],[5000]);assert [(c.start,c.end) for c in clips]==[(3000,5500)] and removed==1500 and not conflicts
    clips,_,conflicts=trim_deaths(source,[(4900,7000)],[5000]);assert any(c.start<=5000<c.end for c in clips) and conflicts
    assert source[0].end==7000

def test_team_and_short_and_disabled():
    s=Signals(death_ranges=[(5500,9000)])
    ev=[(5000,0,1)];orig=[Segment(0,10000)];cfg=validate_settings({})
    for vertical in (False,True):
        r=DirectorSession(10000,ev,s,cfg,orig,ExportOptions(),vertical).run();assert all(c.end<=5500 or c.start>=9000 for c in r.clips) and any(c.start<=5000<c.end for c in r.clips)
        r.set_disabled(['death']);r.run();assert r.clips[-1].end>5500

def test_analysis_roundtrip(tmp_path):
    source=tmp_path/'sample';source.write_bytes(b'abc')
    raw=serialize_analysis([(5000,0,1)],Signals(death_ranges=[(5500,9000)]),{},source=source)
    data,_=restore_analysis(raw,source);assert data[1].death_ranges==[(5500,9000)]

def test_bridge_requires_anchors_and_same_image():
    a=raw_pattern();b=bytes(W*H)
    assert bridge_verified_gaps([a,a,a],[2,None,2],W,H)==[2,2,2]
    assert bridge_verified_gaps([a,b,a],[2,None,2],W,H)==[2,None,2]
    assert bridge_verified_gaps([a,a,a],[2,None,3],W,H)==[2,None,3]

@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='FFmpeg gerekli')
def test_real_video_template(tmp_path):
    ff=shutil.which('ffmpeg');source=tmp_path/'template.mkv';a=raw_pattern();b=bytes(W*H)
    subprocess.run([ff,'-v','error','-f','rawvideo','-pix_fmt','gray','-s',f'{W}x{H}','-r','4','-i','pipe:0','-c:v','ffv1',str(source)],input=b*4+a*8+b*4,check=True)
    meta={'width':W,'height':H,'duration_ms':4000};template=capture_template(source,ff,meta,[0,0,1,1],1500)
    assert scan_deaths(source,ff,meta,template)==[(1000,3000)]
