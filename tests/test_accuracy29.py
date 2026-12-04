from core.kill_scan import Counter,read_batch_robust,tesseract_path
from core.auto_director import build_plan,Signals,validate_settings
import pytest

def feed(values):
    c=Counter()
    for i,n in enumerate(values):c.feed(i*125,n)
    return c

def test_hud_absence_and_death_dont_reset():
    c=feed([0]*8+[1]*8+[None]*48+[0]*8+[1]*8+[2]*8)
    assert [(a,b) for _,a,b in c.events]==[(0,1),(1,2)]
    assert c.lower==1

def test_single_wrong_read_and_gap():
    c=feed([0]*8+[1]+[None]*12+[0]*4+[1,None,1,1]+[2]*3)
    assert [(a,b) for _,a,b in c.events]==[(0,1),(1,2)]

def test_jump_is_not_kill():
    c=feed([4]*8+[90]*8+[4]*8+[5]*4+[9]*16+[10]*8)
    assert [(a,b) for _,a,b in c.events]==[(4,5),(9,10)] and c.jumps==1

def test_strict_no_death_candidates_even_with_valid_kill():
    s=Signals(motion=[.01]*100,audio=[.01]*100,sound_hits=[(18000,.99)])
    s.motion[72]=.8;s.audio[72]=.8
    p=build_plan(25000,[(5000,0,1)],s,validate_settings({'before':1,'after':1}))
    assert any(c.start<=4000 and c.end>=6000 for c in p.clips)
    assert any(c.start<=18000<c.end for c in p.clips) and not p.candidate_times
    p=build_plan(25000,[],s,validate_settings({}));assert not p.removed and not p.events

def test_all_horizontal_events_kept_and_short_budget_report():
    ev=[(3000+i*5000,i,i+1) for i in range(14)]
    s=Signals();st=validate_settings({'before':1,'after':1,'short_seconds':15})
    p=build_plan(75000,ev,s,st);assert all(any(c.start<=t<c.end for c in p.clips) for t,_,_ in ev)
    short=build_plan(75000,ev,s,st,True);assert short.duration<=15000 and any('dışarıda' in r for r in short.report)

@pytest.mark.skipif(not tesseract_path(),reason='Tesseract gerekli')
def test_real_batch_digits_and_missing_hud():
    from PIL import Image,ImageDraw,ImageFont
    from pathlib import Path
    font=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
    if not font.exists():pytest.skip('Test fontu yok')
    f=ImageFont.truetype(str(font),48);frames=[]
    values=[0]*3+[1]*3+[None]*20+[0]*3+[1]*3+[2]*3+[3]*3+[None]*3+[4]*3
    for n in values:
        im=Image.new('L',(112,64),20)
        if n is not None:ImageDraw.Draw(im).text((56,32),str(n),font=f,fill=240,anchor='mm')
        frames.append(im.tobytes())
    unique=list(dict.fromkeys(frames));observed=read_batch_robust(tesseract_path(),unique,112,64)
    assert observed==list(dict.fromkeys(values)),observed
    c=feed([dict(zip(unique,observed))[x] for x in frames]);assert [(a,b) for _,a,b in c.events]==[(0,1),(1,2),(2,3),(3,4)]

def test_zero_anchor_ignores_desktop_numbers():
    c=Counter(require_zero=True)
    for i,n in enumerate([30]*16+[31]*12+[None]*8+[0]*8+[1]*8+[2]*8):c.feed(i*125,n)
    assert [(a,b) for _,a,b in c.events]==[(0,1),(1,2)]
