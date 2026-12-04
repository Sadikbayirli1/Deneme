from copy import deepcopy
import pytest
from core.auto_director import Signals,build_plan,validate_settings
from core.auto_team import DirectorSession
from core.edit_model import Segment
from core.flow_policy import protected,safe_transition,enforce
from engine.export_options import ExportOptions

def calm(n=160):return Signals(motion=[.01]*n,audio=[.03]*n,light=[.5]*n,color=[.35]*n)

def test_missing_signals_and_short_clips():
    a,b=Segment(0,3000),Segment(5000,8000)
    settings={'no_stutter':False}
    assert safe_transition(a,b,Signals(),[],settings)[0]=='cut'
    assert safe_transition(a,Segment(5000,6200),calm(),[],settings)[0]=='cut'
    assert safe_transition(a,b,calm(),[],settings)==('fade',160)

@pytest.mark.parametrize('t',[2490,2650,2800,3000,4650,5000,5350,5510])
def test_protected_overlap(t):
    assert safe_transition(Segment(0,3000),Segment(5000,8000),calm(),[t],{'no_stutter':False})[0]=='cut'

def test_full_window_peak():
    s=calm();s.motion[10]=.2
    assert safe_transition(Segment(0,3000),Segment(5000,8000),s,[],{'no_stutter':False})[0]=='cut'

def test_no_duplicate_fades():
    s=calm();clips=[Segment(i*5000,i*5000+3000,transition='fade',transition_ms=160) for i in range(5)]
    enforce(clips,s,[],{'no_stutter':False})
    assert [c.transition for c in clips]==['fade','cut','fade','cut','cut']

def test_protected_heavy_even_aggressive():
    clips=[Segment(0,3000,effect='flash',speed=.8,motion='zoom_in'),Segment(5000,8000,effect='punch')]
    enforce(clips,calm(),[2000],{'flow':False,'intensity':'Agresif'})
    assert clips[0].speed==1 and clips[0].effect=='none' and clips[0].motion=='none'
    assert clips[1].effect=='punch'

@pytest.mark.parametrize('style',['Hızlı Kill','Sinematik','Ritimli'])
def test_balanced_never_forces_style(style):
    cfg=validate_settings({'flow':False,'style':style,'intensity':'Dengeli','no_stutter':False})
    s=calm();events=[(4000,0,1),(14000,1,2),(24000,2,3)]
    original=[Segment(0,30000)];r=DirectorSession(30000,events,s,cfg,original,ExportOptions()).run()
    assert all(c.effect=='none' and c.color_effect=='none' and c.speed==1 and c.motion=='none' for c in r.clips)
    assert original==[Segment(0,30000)]
    assert all(any(c.start<=t<c.end for c in r.clips) for t,_,_ in events)

def test_optional_guard_disabled_cannot_bypass_final_policy():
    cfg=validate_settings({'flow':True,'no_stutter':False,'disabled_tasks':['guard','limit','seam']})
    r=DirectorSession(30000,[(4000,0,1),(14000,1,2)],calm(),cfg,[Segment(0,30000)],ExportOptions()).run()
    r.clips[0].effect='punch';r.clips[0].speed=.8;r.clips[0].transition='zoomin';r.validate_final()
    assert r.clips[0].effect=='none' and r.clips[0].speed==1 and r.clips[0].transition in ('cut','fade')


def test_heavy_effect_rest_is_measured_after_previous_effect_ends():
    clips=[Segment(0,5000,effect='punch'),Segment(6000,10000,effect='flash')]
    enforce(clips,calm(),[],{'flow':False,'intensity':'Agresif'})
    assert clips[0].effect=='punch' and clips[1].effect=='none'
