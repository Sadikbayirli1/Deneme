"""OTO V5.36: only cut with corroborated evidence; protect source and events."""
from copy import deepcopy
from pathlib import Path
import hashlib
import importlib.util
import shutil
import subprocess
import sys
import types
import numpy as np
import pytest
from core.auto_director import Signals, build_plan, validate_settings
from core.auto_team import DirectorSession
from core.edit_model import Segment
from core.kill_review import removed_rows
from core.selection_policy import candidates
from engine.export_options import ExportOptions

TOTAL=30000

def signals(m=.001,a=.001,total=TOTAL):
    return Signals(motion=[m]*(total//250),audio=[a]*(total//250))

def session(s, events=(), cfg=None, original=None, vertical=False):
    return DirectorSession(TOTAL,events,s,validate_settings(cfg or {}),original or [Segment(0,TOTAL)],ExportOptions(),vertical).run()

def coverage(r,a,b):
    from core.kill_review import subtract_ranges
    return not subtract_ranges([(a,b)],[(c.start,c.end) for c in r.clips])

@pytest.mark.parametrize('vertical',[False,True])
@pytest.mark.parametrize('legacy',[{}, {'strict_kills':False}, {'protect_candidates':True,'safe_fallback':True}])
def test_no_kill_no_template_no_permission_never_cuts(vertical,legacy):
    s=signals();s.motion[44]=.8;s.audio[44]=.8;s.sound_hits=[(11000,.99)]
    r=session(s,cfg=legacy,vertical=vertical)
    assert not r.removed and not r.fallback and not r.candidate_kept
    assert 'Fallback aday seçimi: kullanılmadı.' in r.report()
    assert any('Ölüm şablonu kalibre edilmedi' in x for x in r.report())

@pytest.mark.parametrize('m,a,template,hits,expected',[
    (.8,0,False,[],False),(0,.8,False,[],False),(.03,.8,False,[],False),
    (.8,.8,True,[],False),(.8,.8,True,[(11000,.86)],False),
    (.8,.8,True,[(16000,.99)],False),(.8,.8,True,[(11000,.94)],True),
    (.8,.8,False,[],True)])
def test_candidate_requires_simultaneous_strong_evidence_and_template_if_present(m,a,template,hits,expected):
    s=signals();s.motion[44]=m;s.audio[44]=a;s.sound_hits=hits;s.sound_templates_available=template
    r=session(s,cfg={'use_candidates':True})
    assert bool(r.fallback)==expected
    assert bool(r.removed)==expected
    assert not r.events and not any(c.kill_badge or c.event_ms>=0 for c in r.clips)
    if expected:assert coverage(r,11000,11350)

def test_candidate_excludes_known_death_even_with_strong_sounds():
    s=signals();s.motion[44]=.8;s.audio[44]=.8;s.death_ranges=[(10000,13000)]
    assert not candidates(s,TOTAL,{'use_candidates':True})
    r=session(s,cfg={'use_candidates':True});assert not r.fallback and r.removed==[(10000,13000)]

def test_death_precedes_quiet_and_protects_verified_kill():
    s=signals();s.death_ranges=[(10800,16000),(21000,24000)];s.audio[37]=.6
    r=session(s,[(11000,1,2)])
    assert coverage(r,10650,11350)
    assert all(c.end<=11350 or c.start>=16000 for c in r.clips)
    assert all(c.end<=21000 or c.start>=24000 for c in r.clips)
    assert r.death_removed_count==2 and r.death_removed_ms>0
    assert any('Ölüm / izleme' in e['reason'] for e in removed_rows(r.clips,TOTAL,r.report(),r.events))
    assert all(c.transition=='cut' for c in r.clips)

def test_death_only_works_when_safe_style_fallback_disabled():
    s=signals(.3,.6);s.death_ranges=[(8000,10000)]
    original=[Segment(0,TOTAL)];old=deepcopy(original)
    r=session(s,cfg={'safe_fallback':False},original=original)
    assert r.removed==[(8000,10000)] and not r.rejected and not r.fallback and original==old
    assert r.death_removed_count==1 and r.death_removed_ms==2000

def test_entire_death_does_not_create_empty_project():
    s=signals();s.death_ranges=[(0,TOTAL)]
    r=session(s);assert r.clips and not r.removed and r.death_removed_ms==0

def test_unknown_and_single_signal_action_preserved_and_quiet_removed():
    s=signals();s.motion[68:72]=[.2]*4;s.audio[88:92]=[.6]*4
    r=session(s,[(7000,0,1)])
    assert coverage(r,4500,10500) and coverage(r,17000,18000) and coverage(r,22000,23000)
    assert r.removed and not r.candidate_kept
    assert any(a<=12000 and b>=14000 for a,b in r.removed)

def test_missing_audio_and_incomplete_signal_preserved():
    for s in (Signals(motion=[0.]*120),Signals(motion=[0.]*120,audio=[0.]*20)):
        r=session(s,[(10000,0,1)])
        assert coverage(r,12000,TOTAL)
        if not s.audio:assert not r.removed

def test_lead_audio_and_reaction_windows_with_longer_default():
    s=signals();s.audio[22]=.6 # 5.5s attack before the 7.5s default start
    r=session(s,[(10000,0,1)],{'style':'Ritimli'})
    assert coverage(r,5250,13500)
    assert validate_settings({'before':1.5,'after':2})['after']==3.5

def test_no_jump_counts_as_verified():
    s=signals(.4,.8);r=session(s,[(10000,3,7)])
    assert not r.events and not r.removed and not r.fallback

def test_horizontal_budget_cannot_discard_kills():
    s=signals();r=session(s,[(5000,0,1),(17000,1,2),(25000,2,3)],{'horizontal_seconds':2})
    assert r.covered_times()=={5000,17000,25000}
    assert sum(c.duration for c in r.clips)>2000

def test_short_exclusions_report_and_never_cut_inside_event():
    s=signals(.1,.1);ev=[(5000,0,1),(15000,1,2),(25000,2,3)]
    r=session(s,ev,{'short_seconds':15},vertical=True)
    assert 0<len(r.covered_times())<len(ev)
    for t in r.covered_times():assert coverage(r,t-350,t+350)
    for t,_,_ in ev:
        if t not in r.covered_times():assert any(line.startswith(f'OLAY DIŞARIDA | {t} |') for line in r.report())

def test_legacy_settings_cannot_opt_in():
    assert validate_settings({'strict_kills':False,'protect_candidates':True})['use_candidates'] is False
    assert validate_settings({'use_candidates':True})['use_candidates'] is True
    assert validate_settings({'use_candidates':'true'})['use_candidates'] is False

@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='FFmpeg gerekli')
def test_real_worker_no_ocr_still_scans_calibrated_death(tmp_path,monkeypatch):
    from core.death_filter import W,H,capture_template
    from engine.export_video import probe_video
    ff=shutil.which('ffmpeg');source=tmp_path/'sample.mkv'
    a=np.zeros((H,W),dtype=np.uint8)+35;a[10:45,12:18]=220;a[10:16,12:80]=220;a[30:36,12:60]=220
    b=bytes(W*H)
    subprocess.run([ff,'-v','error','-f','rawvideo','-pix_fmt','gray','-s',f'{W}x{H}','-r','4','-i','pipe:0','-c:v','ffv1',str(source)],input=b*4+a.tobytes()*8+b*4,check=True)
    digest=hashlib.sha256(source.read_bytes()).hexdigest();meta=probe_video(source)
    tpl=capture_template(source,ff,meta,[0,0,1,1],1500)
    class Signal:
        def __init__(self,*args):self.values=[]
        def emit(self,*values):self.values.append(values)
    class QThread:
        def __init__(self,*args):pass
    qt=types.ModuleType('PySide6.QtCore');qt.QThread=QThread;qt.Signal=Signal
    monkeypatch.setitem(sys.modules,'PySide6.QtCore',qt)
    monkeypatch.setenv('SB_ANALYSIS_CACHE',str(tmp_path/'cache'))
    spec=importlib.util.spec_from_file_location('test_selection_worker','workers/kill_scan.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    worker=mod.KillScan(str(source),meta,None,settings=validate_settings({'safe_fallback':False}),death_template=tpl)
    worker.run();assert worker.failed.values==[] and worker.found.values==[([],)]
    s=worker.context_ready.values[0][0];assert s.death_scan_status=='complete' and s.death_ranges==[(1000,3000)]
    r=DirectorSession(4000,[],s,validate_settings({'safe_fallback':False}),[Segment(0,4000)],ExportOptions()).run()
    assert r.removed==[(1000,3000)] and r.death_removed_count==1 and not r.fallback
    assert hashlib.sha256(source.read_bytes()).hexdigest()==digest
