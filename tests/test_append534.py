from pathlib import Path
from copy import deepcopy
import subprocess, shutil
import pytest
from core.source_join import append_media,extend_edit
from core.edit_model import EditModel,Segment
from core.auto_team import DirectorSession
from core.auto_director import Signals,validate_settings
from core.kill_scan import Counter
from engine.export_options import ExportOptions
from engine.export_video import export_segments,probe_video


def test_append_keeps_previous_edit_and_undo():
    m=EditModel();m.load(10000);m._change([Segment(500,2500,effect='vivid'),Segment(7000,9000)],0)
    old=deepcopy(m.clips);extend_edit(m,10000,18000,[14000]);assert m.clips[:2]==old
    assert [(c.start,c.end) for c in m.clips[2:]]==[(10000,14000),(14000,18000)]
    assert m.undo() and m.clips==old and m.total==18000
    assert m.redo() and len(m.clips)==4


def test_scoped_oto_keeps_old_clips():
    old=Segment(1000,3000,effect='vivid',speed=.9)
    s=DirectorSession(20000,[(2500,0,1),(16000,0,1)],Signals(),dict(validate_settings({}),source_boundaries=[10000]),[old,Segment(10000,20000)],ExportOptions(),scope_start=10000).run()
    assert s.clips[0]==old and all(c.start>=10000 for c in s.clips[1:])
    assert any(c.start<=16000<c.end for c in s.clips)


def test_unclassified_new_source_kept():
    r=DirectorSession(20000,[(2500,0,1)],Signals(),dict(validate_settings({}),source_boundaries=[10000]),[Segment(0,10000),Segment(10000,20000)],ExportOptions()).run()
    assert any(c.start==10000 and c.end==20000 for c in r.clips)


def test_action_candidate_retained_without_fake_kill():
    sig=Signals(motion=[.01]*80,audio=[.01]*80);sig.motion[56]=.25;sig.audio[56]=.8
    r=DirectorSession(20000,[(3000,0,1)],sig,validate_settings({}),[Segment(0,20000)],ExportOptions()).run()
    assert any(c.start<=14000<c.end and c.event_ms==-1 and not c.kill_badge for c in r.clips)
    assert r.events==[(3000,0,1)] and not any('AKSİYON ADAYI' in x for x in r.report())
    assert all(c.transition=='cut' for c in r.clips)


def test_counter_resets_between_sources():
    c=Counter()
    for i,n in enumerate([0]*3+[1]*3):c.feed(i*125,n)
    c.reset_source(1000)
    for i,n in enumerate([8]*3+[9]*3):c.feed(1000+i*125,n)
    assert [(a,b) for _,a,b in c.events]==[(0,1),(8,9)]


@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='FFmpeg required')
def test_real_append_and_export(tmp_path):
    a=tmp_path/'a.mp4';b=tmp_path/'b.mp4'
    for p,src in [(a,'testsrc2'),(b,'smptebars')]:
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'{src}=size=160x90:rate=24:duration=2','-c:v','libx264','-pix_fmt','yuv420p','-threads','2',str(p)],check=True)
    originals=[p.read_bytes() for p in (a,b)]
    path,meta,ends=append_media(a,[b],tmp_path/'joined');assert ends==[2000,4000] and abs(meta['duration_ms']-4000)<50 and meta['fps']==24
    assert [p.read_bytes() for p in (a,b)]==originals
    out=tmp_path/'out.mp4';export_segments(path,[Segment(0,1200),Segment(2400,3800)],out,options=ExportOptions(profile='source',encoder='cpu'))
    assert abs(probe_video(out)['duration_ms']-2600)<100
