from copy import deepcopy
from dataclasses import asdict
import shutil, subprocess
import pytest
from core.auto_team import DirectorSession,TASKS,AGENTS,complement,duration
from core.auto_director import Signals,validate_settings
from core.edit_model import Segment
from engine.export_options import ExportOptions
from engine.export_video import export_segments,probe_video

def signal(total,m=.03,l=.5,a=.1,c=.3):
    n=total//250+1
    return Signals(motion=[m]*n,light=[l]*n,color=[c]*n,audio=[a]*n,motion_x=[.7]*n)

def run(total=30000,ev=None,s=None,settings=None,vertical=False,opts=None,original=None,music=''):
    return DirectorSession(total,ev if ev is not None else [(5000,0,1),(15000,1,2),(25000,2,3)],s or signal(total),validate_settings(settings or {}),original or [Segment(0,total)],opts or ExportOptions(),vertical,music).run()

def test_each_task_runs_and_is_auditable():
    r=run()
    assert len(TASKS)==len(set(t[1] for t in TASKS))==42
    assert len(r.log)==42 and all(x['detail'] and x['status']=='İşlendi' for x in r.log)
    assert all(r.stage_status(key)=='Tamam' for key,_,_ in AGENTS)
    assert all(any(c.start<=t<c.end for c in r.clips) for t in r.times)
    assert r.removed==complement(r.clips,30000)

def test_strict_no_death_and_no_mutation():
    original=[Segment(0,30000,effect='vivid')];opts=ExportOptions(music_volume=.5)
    s=signal(30000,m=.5,a=.8);s.sound_hits=[(18000,.99)]
    r=run(ev=[(5000,0,1)],s=s,opts=opts,original=original)
    assert [(c.start,c.end) for c in r.clips]==[(0,30000)] and not r.candidate_kept
    assert original==[Segment(0,30000,effect='vivid')] and opts.music_volume==.5
    r=run(ev=[],s=s,opts=opts,original=original,settings={"safe_fallback":False});assert r.rejected and r.clips==original and r.options==opts

def test_replan_task_disabled_and_resume_deterministic():
    r=run(s=signal(30000,l=.12))
    assert all(c.color_effect=='soft_lift' for c in r.clips)
    original=deepcopy(r.clips);r.set_disabled([t[1] for t in TASKS if t[0]=='color']);r.step();assert r.index==1
    r.run();assert all(c.color_effect=='none' for c in r.clips) and r.stage_status('color')=='Kapalı'
    assert [(c.start,c.end) for c in original]==[(c.start,c.end) for c in r.clips]
    r.set_disabled([]);r.run();assert r.clips==original

def test_cut_group_off_preserves_manual_order():
    old=[Segment(13000,16000),Segment(2000,6000)]
    r=run(original=old,settings={'disabled_tasks':[t[1] for t in TASKS if t[0]=='cut']})
    assert [(c.start,c.end) for c in r.clips]==[(13000,16000),(2000,6000)]
    assert r.stage_status('cut')=='Kapalı'

def test_flow_and_contextual_transition_safety():
    r=run(s=signal(30000,m=.25,a=.9));assert all(c.speed==1 and c.transition=='cut' and c.motion=='none' and c.effect=='none' for c in r.clips)
    q=run(s=signal(30000,m=.005,a=.005),settings={'no_stutter':False});assert {c.transition for c in q.clips[:-1]}=={'cut','fade'}
    for a,b in zip(q.clips,q.clips[1:]):
        if a.transition!='cut':assert a.transition_ms<=min(a.timeline_duration,b.timeline_duration)//4
    assert q.clips[-1].transition=='cut'

def test_opt_in_short_accent_and_no_kill_loss():
    r=run(s=signal(30000,m=.025,a=.4,l=.4),settings={'flow':False,'style':'Hızlı Kill','intensity':'Agresif'})
    assert any(c.effect=='flash' for c in r.clips)
    assert all(c.duration<=550 for c in r.clips if c.effect in ('flash','punch'))
    assert all(any(c.start<=t<c.end for c in r.clips) for t in r.times)
    assert all(c.transition=='cut' for c,n in zip(r.clips,r.clips[1:]) if c.end==n.start)

def test_audio_options_and_disabled_are_non_destructive():
    r=run(music='local.wav');assert r.options.music_path=='local.wav' and r.options.duck_music and r.options.normalize_audio and r.options.sfx and r.options.music_volume<=.17
    r=run(music='local.wav',settings={'disabled_tasks':[t[1] for t in TASKS if t[0]=='audio']});assert not r.options.music_path and not r.options.sfx and not r.options.normalize_audio

def test_independent_shorts_and_saved_task_settings():
    ev=[(4000+i*5000,i,i+1) for i in range(25)];st={'short_seconds':30,'disabled_tasks':['accent','invalid','accent']}
    a=run(130000,ev,settings=st);before=deepcopy(a.clips);b=run(130000,ev,settings=st,vertical=True)
    assert a.clips==before and a.options.profile=='1080p60' and b.options.profile=='vertical' and duration(b.clips)<=30000 and b.clips!=a.clips
    assert validate_settings(st)['disabled_tasks']==['accent']

@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='FFmpeg gerekli')
def test_team_real_horizontal_and_vertical_exports(tmp_path):
    src=tmp_path/'source.mp4';subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=12:duration=6','-f','lavfi','-i','sine=frequency=440:duration=6','-c:v','libx264','-threads','2','-c:a','aac','-shortest',str(src)],check=True)
    ev=[(1300,0,1),(4700,1,2)];s=signal(6000,m=.01,l=.1,a=.03)
    for vertical in (False,True):
        r=run(6000,ev,s,{'before':.75,'after':.8,'sfx':False},vertical,ExportOptions(encoder='cpu',quality=22))
        r.options.profile='proxy_vertical' if vertical else 'proxy'
        out=tmp_path/f'out{vertical}.mp4';export_segments(src,r.clips,out,options=r.options)
        m=probe_video(out);assert m['fps']==12 and m['has_audio'] and (m['height']>m['width'])==vertical
        assert abs(m['duration_ms']-duration(r.clips))<300
