from copy import deepcopy
from core.auto_director import Signals,validate_settings
from core.auto_team import DirectorSession,TASKS
from core.edit_model import Segment
from engine.export_options import ExportOptions


def run(signals, events=(), settings=None, original=None, vertical=False):
    return DirectorSession(20000,events,signals,validate_settings(settings or {}),original or [Segment(0,20000)],ExportOptions(),vertical).run()


def test_no_kill_runs_all_tasks_and_preserves_active_footage():
    s=Signals(motion=[.1]*80,audio=[.3]*80,light=[.12]*80)
    r=run(s)
    assert not r.fallback and not r.rejected and len(r.log)==len(TASKS)
    assert [(c.start,c.end) for c in r.clips]==[(0,20000)]
    assert r.clips[0].color_effect=='soft_lift' and r.options.normalize_audio
    assert not r.options.sfx and not r.clips[0].kill_badge


def test_safe_quiet_edge_trim_with_interior_preserved():
    s=Signals(motion=[0.]*12+[.12]*20+[0.]*12+[.12]*24+[0.]*12,audio=[0.]*12+[.2]*20+[0.]*12+[.2]*24+[0.]*12)
    r=run(s)
    assert not r.fallback and [(c.start,c.end) for c in r.clips]==[(0,20000)]
    assert r.removed==[]


def test_no_audio_or_all_quiet_does_not_cut():
    for s in [Signals(motion=[0.]*80),Signals(motion=[0.]*80,audio=[0.]*80),Signals(motion=[0.]*80,audio=[0.]*10)]:
        r=run(s);assert not r.rejected and r.removed==[]


def test_death_templates_apply_even_without_kills():
    s=Signals(motion=[.1]*80,audio=[.1]*80,death_ranges=[(7000,10000)])
    r=run(s);assert not r.fallback and [(c.start,c.end) for c in r.clips]==[(0,7000),(10000,20000)]
    assert not any(c.kill_badge for c in r.clips)


def test_strict_still_does_not_promote_loud_deaths_to_kills():
    s=Signals(motion=[.4]*80,audio=[.8]*80,sound_hits=[(12000,.99)])
    r=run(s,[(5000,0,1)])
    assert not r.fallback and [(c.start,c.end) for c in r.clips]==[(0,20000)] and not r.candidate_kept


def test_fallback_can_be_disabled_and_original_is_unchanged():
    original=[Segment(10000,20000),Segment(0,8000)]
    before=deepcopy(original)
    s=Signals(motion=[.1]*80,audio=[.1]*80)
    r=run(s,original=original);assert [(c.start,c.end) for c in r.clips]==[(10000,20000),(0,8000)] and original==before
    assert run(s,settings={'safe_fallback':False}).rejected
    assert run(s,vertical=True).options.profile=='vertical'


def test_worker_continues_with_no_counter_on_real_video(tmp_path,monkeypatch):
    # Isolate the worker logic from Qt (Windows UI not tested).
    import importlib.util, sys, types, shutil, subprocess
    import pytest
    ff=shutil.which('ffmpeg')
    if not ff:pytest.skip('FFmpeg gerekli')
    class Signal:
        def __init__(self,*args):self.values=[]
        def emit(self,*values):self.values.append(values)
    class QThread:
        def __init__(self,*args):pass
    qt=types.ModuleType('PySide6.QtCore');qt.QThread=QThread;qt.Signal=Signal
    monkeypatch.setitem(sys.modules,'PySide6.QtCore',qt)
    spec=importlib.util.spec_from_file_location('test_fallback_worker','workers/kill_scan.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    src=tmp_path/'source.mp4'
    subprocess.run([ff,'-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=12:duration=3','-f','lavfi','-i','sine=frequency=440:duration=3','-c:v','libx264','-threads','2','-c:a','aac','-shortest',str(src)],check=True)
    from engine.export_video import probe_video
    worker=mod.KillScan(str(src),probe_video(src),None,settings=validate_settings({}))
    worker.run()
    assert worker.failed.values==[] and worker.found.values==[([],)]
    s=worker.context_ready.values[0][0]
    assert len(s.motion)>=10 and len(s.audio)>=10
    assert any('görüntü/ses' in line for line in worker.audit_ready.values[-1][0])
    r=DirectorSession(3000,[],s,validate_settings({}),[Segment(0,3000)],ExportOptions()).run()
    assert not r.fallback and r.options.normalize_audio and not r.removed
