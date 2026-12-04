from core.kill_review import rows,restore_window
from core.kill_scan import Counter
from core.auto_team import DirectorSession
from core.auto_director import Signals,validate_settings
from core.edit_model import Segment,EditModel
from engine.export_options import ExportOptions

def test_counter_uncertain_visible_and_confirmed_distinct():
    c=Counter()
    for i,n in enumerate([2]*4+[3]*2+[2]*4+[3]*4+[7]*12):c.feed(i*125,n)
    c.flush_candidate()
    r=rows(c.events,c.report(),[Segment(1000,2000)],{},False)
    assert any(e['status']=='ADAY' and e['b']==3 for e in r)
    assert any(e['status']=='KABUL' and e['b']==3 for e in r)
    assert any(e['status']=='BELİRSİZ' and e['b']==7 for e in r)

def test_restore_without_overlap_and_undo():
    m=EditModel();m.load(12000);m._change([Segment(0,2000),Segment(5000,8000)],0)
    before=m.snapshot();out=restore_window(m.clips,3000,12000,2,3,True)
    assert [(c.start,c.end) for c in out]==[(0,2000),(2000,5000),(5000,8000)]
    assert out[1].event_ms==3000 and not out[1].kill_badge
    assert m._change(out,0) and m.undo() and m.snapshot()==before

def test_default_quality_no_badges_all_kills():
    events=[(i*4000, i-1,i) for i in range(1,6)]
    r=DirectorSession(25000,events,Signals(),validate_settings({}),[Segment(0,25000)],ExportOptions(badges=True,quality=20)).run()
    assert not r.options.badges and not any(c.kill_badge for c in r.clips)
    assert r.options.quality==16 and r.options.encoder=='cpu'
    assert all(any(c.start<=t<c.end for c in r.clips) for t,_,_ in events)

def test_short_exclusions_explain_real_stage():
    events=[(i*4000,i-1,i) for i in range(1,12)]
    cfg=validate_settings({'short_seconds':15})
    r=DirectorSession(50000,events,Signals(),cfg,[Segment(0,50000)],ExportOptions(),True).run()
    audit=rows(events,r.report(),r.clips,cfg,True)
    assert any(not e['included'] for e in audit)
    assert all('Shorts' in e['reason'] for e in audit if not e['included'])

def test_badges_explicit_opt_in():
    r=DirectorSession(8000,[(4000,0,1)],Signals(),validate_settings({'badges':True}),[Segment(0,8000)],ExportOptions()).run()
    assert r.options.badges and any(c.kill_badge for c in r.clips)

def test_export_badges_disabled_even_on_legacy_segment(tmp_path):
    import shutil, subprocess, pytest
    from engine.export_video import export_segments,probe_video
    ff=shutil.which('ffmpeg')
    if not ff:pytest.skip('FFmpeg gerekli')
    src=tmp_path/'source.mp4';out=tmp_path/'no_badge.mp4';on=tmp_path/'badge.mp4'
    subprocess.run([ff,'-v','error','-f','lavfi','-i','color=gray:size=320x180:rate=24:duration=2','-c:v','libx264','-threads','2',str(src)],check=True)
    clip=Segment(0,2000,event_ms=500,kill_badge=True)
    export_segments(src,[clip],out,options=ExportOptions(encoder='cpu'))
    export_segments(src,[clip],on,options=ExportOptions(encoder='cpu',badges=True))
    def frame(p):
        return subprocess.check_output([ff,'-v','error','-ss','0.65','-i',str(p),'-frames:v','1','-f','rawvideo','-pix_fmt','gray','pipe:1'])
    a,b=frame(out),frame(on)
    assert len(a)==len(b)==320*180
    assert max(a)-min(a)<5 and max(b)-min(b)>70
    assert probe_video(out)['fps']==24
