from core.edit_model import Segment, EditModel
from core.kill_review import removed_rows, restore_range, subtract_ranges
from core.auto_team import DirectorSession, task_category
from core.auto_director import Signals, validate_settings
from engine.export_options import ExportOptions


def test_every_removed_interval_even_no_ocr():
    clips=[Segment(9000,11000),Segment(1000,2000),Segment(5000,7000)]
    report=['ARALIK DIŞARIDA | 2000 | 5000 | Ölüm şablonu']
    rows=removed_rows(clips,12000,report,[],max_ms=1000)
    assert sum(r['end']-r['start'] for r in rows)==7000
    assert any('Ölüm şablonu' in r['reason'] for r in rows)
    assert any('kesin nedeni kaydedilmemiş' in r['reason'] for r in rows)
    assert all('OCR’nin kaçırdığı' in r['reason'] for r in rows)
    out=clips
    for r in rows:out=restore_range(out,r['start'],r['end'],12000)
    assert not removed_rows(out,12000)
    assert sum(c.duration for c in out)==12000


def test_review_restore_undo_and_overlap():
    m=EditModel();m.load(9000);m._change([Segment(2000,4000),Segment(6000,8000)],0)
    before=m.snapshot();out=restore_range(m.clips,1000,7000,9000)
    assert [(c.start,c.end) for c in out]==[(1000,2000),(2000,4000),(4000,6000),(6000,8000)]
    assert m._change(out,0) and m.undo() and m.snapshot()==before


def test_real_reason_for_removed_ranges():
    r=DirectorSession(12000,[(6000,0,1)],Signals(motion=[.005]*48,audio=[.005]*48),validate_settings({}),[Segment(0,12000)],ExportOptions()).run()
    gaps=removed_rows(r.clips,12000,r.report(),r.events)
    assert gaps and any('düşük ses ve hareket' in e['reason'] for e in gaps)
    assert all('OCR’nin kaçırdığı' in e['reason'] for e in gaps)


def test_task_change_log_and_safe_intensity():
    cfg=validate_settings({'intensity':'Güvenli','preview_quality':'fast'})
    assert cfg['preview_quality']=='fast'
    r=DirectorSession(12000,[(3000,0,1),(9000,1,2)],Signals(),cfg,[Segment(0,12000)],ExportOptions()).run()
    assert all(c.transition=='cut' for c in r.clips)
    assert task_category('coverage')=='Rapor'
    assert all('changed' in row and 'category' in row for row in r.log)


def test_local_cache_source_or_region_change(tmp_path,monkeypatch):
    from core.analysis_cache import cache_key, load, save
    monkeypatch.setenv('SB_ANALYSIS_CACHE',str(tmp_path/'cache'))
    src=tmp_path/'source.mp4';src.write_bytes(b'original')
    settings=validate_settings({});key=cache_key(src,[0,0,.1,.1],settings,None)
    assert key and load(key,src) is None
    assert save(key,src,[(1000,0,1)],Signals(),settings,['test'],[100])
    saved,report,beats=load(key,src);assert saved[0]==[[1000,0,1]] and report==['test'] and beats==[100]
    assert key!=cache_key(src,[0,0,.2,.1],settings,None)
    src.write_bytes(b'changed source');assert cache_key(src,[0,0,.1,.1],settings,None)!=key and load(key,src) is None


def test_720p_proxy_real_output(tmp_path):
    import subprocess,shutil,pytest
    from engine.export_video import export_segments,probe_video
    ff=shutil.which('ffmpeg')
    if not ff:pytest.skip('FFmpeg gerekli')
    src=tmp_path/'source.mp4'
    subprocess.run([ff,'-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=24:duration=1','-c:v','libx264','-threads','2',str(src)],check=True)
    for profile,wh in [('proxy720',(1280,720)),('proxy720_vertical',(720,1280))]:
        out=tmp_path/(profile+'.mp4')
        export_segments(src,[Segment(0,1000)],out,options=ExportOptions(profile=profile,encoder='cpu'))
        m=probe_video(out);assert (m['width'],m['height'])==wh and m['fps']==24
