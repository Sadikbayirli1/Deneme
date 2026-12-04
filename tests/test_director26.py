import subprocess, shutil
import pytest
from core.auto_director import Signals,build_plan,validate_settings,serialize_analysis,restore_analysis
from core.context_scan import scan_context
from engine.export_video import export_segments,probe_video
from engine.export_options import ExportOptions

SET={'style':'Hızlı Kill','before':1.5,'after':2.,'threshold':-32,'silence':.65,'strict_kills':False}

def sig(total,m=.05,a=.12,l=.5,c=.3):
    n=total//250+1
    return Signals([m]*n,[l]*n,[c]*n,[a]*n)

def check(p,total,events):
    assert p.clips
    for c in p.clips:c.validate(total)
    for i,c in enumerate(p.clips[:-1]):
        if c.transition!='cut':assert c.transition_ms<min(c.timeline_duration,p.clips[i+1].timeline_duration)-80
    for t,_,_ in events:assert any(c.start<=t<c.end for c in p.clips)
    assert p.clips[-1].transition=='cut'
    assert not any(a.end>b.start for a,b in zip(p.clips,p.clips[1:]))

@pytest.mark.parametrize('style',['Hızlı Kill','Sinematik','Ritimli'])
def test_context_plan_protects_kills(style):
    ev=[(3000,0,1),(4500,1,2),(13000,2,3),(21000,3,4)]
    p=build_plan(26000,ev,sig(26000,m=.005,a=.005),dict(SET,style=style));check(p,26000,ev)
    assert p.events==4 and p.removed and p.duration<26000
    assert sum(c.effect in ('flash','punch','glitch','shake') for c in p.clips)<len(p.clips)
    assert any(c.audio_fade for c in p.clips)

@pytest.mark.parametrize('light,color,expected',[(.1,.5,'soft_lift'),(.5,.08,'soft_vivid'),(.5,.4,'none')])
def test_color_conditional(light,color,expected):
    p=build_plan(10000,[(4000,0,1)],sig(10000,l=light,c=color),SET)
    assert p.clips[0].effect==expected

def test_silent_motion_protection():
    e=[(4000,0,1)]
    a=build_plan(10000,e,sig(10000,m=.0,a=0),SET)
    b=build_plan(10000,e,sig(10000,m=.08,a=0),SET)
    assert a.duration<b.duration
    check(a,10000,e);check(b,10000,e)

def test_no_signal_keeps_source_and_no_fake_kill():
    p=build_plan(10000,[],Signals(),SET)
    assert p.events==0 and not p.removed and p.clips[0].duration==10000

def test_fallback_requires_both_signals():
    s=sig(12000,m=.0,a=.0)
    s.audio[16]=.5
    assert not build_plan(12000,[],s,SET).removed
    s.motion[16]=.2
    assert not build_plan(12000,[],s,SET).removed
    p=build_plan(12000,[],s,dict(SET,use_candidates=True));assert p.removed and p.events==0 and any(c.start<=4000<c.end for c in p.clips)

def test_shorts_independent_and_budget():
    ev=[(t,0,1) for t in range(3000,150000,6500)]
    s=sig(155000)
    long=build_plan(155000,ev,s,SET);short=build_plan(155000,ev,s,SET,True)
    assert short.format=='vertical' and long.format=='1080p60'
    assert short.duration<=55000 and short.duration<long.duration
    assert short.clips!=long.clips

def test_analysis_save_and_source_guard(tmp_path):
    src=tmp_path/'v';src.write_bytes(b'video');data=serialize_analysis([(2000,0,1)],sig(3000),SET,source=src,report=['ok'])
    args,report=restore_analysis(data,src);assert args[0][0][0]==2000 and args[1].motion and report==['ok']
    src.write_bytes(b'new video')
    with pytest.raises(ValueError):restore_analysis(data,src)
    with pytest.raises(ValueError):validate_settings(dict(SET,before=-1))

@pytest.mark.skipif(not shutil.which('ffmpeg') or not shutil.which('ffprobe'),reason='FFmpeg gerekli')
def test_actual_scan_and_two_outputs(tmp_path):
    src=tmp_path/'clip.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=12:duration=5','-f','lavfi','-i','sine=frequency=440:duration=5','-c:v','libx264','-threads','2','-c:a','aac','-shortest',str(src)],check=True)
    s=scan_context(src,shutil.which('ffmpeg'),True,duration_ms=5000)
    assert len(s.motion)==20 and len(s.audio)>=19 and max(s.motion)>0 and max(s.audio)>0
    ev=[(1250,0,1),(3800,1,2)]
    settings=dict(SET,before=.7,after=.7)
    for vertical in (False,True):
        p=build_plan(5000,ev,s,settings,vertical);check(p,5000,ev)
        out=tmp_path/('short.mp4' if vertical else 'wide.mp4')
        export_segments(src,p.clips,out,options=ExportOptions(profile=p.format,encoder='cpu',normalize_audio=True))
        m=probe_video(out)
        assert (m['width'],m['height'],m['fps'])==((1080,1920,12) if vertical else (1920,1080,12))
