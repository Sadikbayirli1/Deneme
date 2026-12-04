"""Harder synthetic HUD tests; no real-game dataset is included."""
import shutil,subprocess
import numpy as np
import pytest
from PIL import Image,ImageDraw
from core.death_filter import (W,H,MaskedTemplate,MATCH_THRESHOLD,templates_from,add_template,capture_template,scan_deaths,trim_deaths,MAX_TEMPLATES)
from core.edit_model import Segment

# Draw stroke-based glyphs rather than depending on OS-installed fonts.
GLYPHS={'D':['1110','1001','1001','1001','1110'],'E':['1111','1000','1110','1000','1111'],'A':['0110','1001','1111','1001','1001'],'T':['1111','0110','0110','0110','0110'],'H':['1001','1001','1111','1001','1001'],'S':['1111','1000','1111','0001','1111'],'P':['1110','1001','1110','1000','1000'],'C':['1111','1000','1000','1000','1111'],'M':['10001','11011','10101','10001','10001'],'K':['1001','1010','1100','1010','1001']}
def image(word,seed,dx=0,dy=0,noise=0):
    rng=np.random.default_rng(seed)
    bg=Image.fromarray(rng.integers(20,175,(7,14),dtype=np.uint8)).resize((W,H),Image.Resampling.BICUBIC)
    draw=ImageDraw.Draw(bg);x=10+dx
    for letter in word:
        glyph=GLYPHS[letter]
        for y,row in enumerate(glyph):
            for j,bit in enumerate(row):
                if bit=='1':draw.rectangle((x+3*j,19+dy+3*y,x+3*j+2,21+dy+3*y),fill=238)
        x+=3*(len(glyph[0])+1)
    return np.clip(np.asarray(bg,dtype=float)+rng.normal(0,noise,(H,W)),0,255).astype(np.uint8)

def item(word,kind='Ölüm',region=(0,0,1,1)):
    return {'region':list(region),'gray':image(word,1).tobytes().hex(),'samples':[image(word,i).tobytes().hex() for i in (2,3,4)],'kind':kind}

@pytest.mark.parametrize('dx,dy,noise',[(0,0,0),(2,-2,4),(3,3,10),(0,0,14)])
def test_varying_background_shift_noise(dx,dy,noise):
    ref=MaskedTemplate(item('DEATH'))
    assert ref.score(image('DEATH',7,dx,dy,noise).tobytes())>=MATCH_THRESHOLD

@pytest.mark.parametrize('word',['MATCH','DEAD','HEAD','','CAMP'])
def test_different_hud_rejected(word):
    assert MaskedTemplate(item('DEATH')).score(image(word,7,0,0,6).tobytes())<MATCH_THRESHOLD

def test_legacy_migration_limit_and_remove():
    legacy=item('DEATH');legacy.pop('kind');legacy.pop('samples')
    collection=add_template(legacy,item('CAMP','Killcam'))
    assert [t['kind'] for t in templates_from(collection)]==['Ölüm','Killcam']
    assert len(templates_from(legacy))==1 and 'templates' not in legacy
    for _ in range(MAX_TEMPLATES-2):collection=add_template(collection,item('MATCH','İzleme'))
    with pytest.raises(ValueError):add_template(collection,item('MATCH'))
    assert templates_from({'schema':2,'templates':[]})==[]

def test_cancel_and_no_templates():
    assert scan_deaths('missing','missing',{},item('DEATH'),cancel=lambda:True)==[]
    assert scan_deaths('missing','missing',{}, {'templates':[]})==[]

@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='FFmpeg gerekli')
def test_multiregion_real_video(tmp_path):
    ff=shutil.which('ffmpeg');source=tmp_path/'multi.mkv'
    frames=[]
    for i in range(28):
        a=image('DEATH' if 4<=i<12 else '',i,2 if i%2 else 0,0,5)
        b=image('CAMP' if 16<=i<24 else '',i+100,0,-2 if i%2 else 0,5)
        frames.append(np.hstack((a,b)).tobytes())
    subprocess.run([ff,'-v','error','-f','rawvideo','-pix_fmt','gray','-s',f'{W*2}x{H}','-r','4','-i','pipe:0','-c:v','ffv1',str(source)],input=b''.join(frames),check=True)
    meta={'width':W*2,'height':H,'duration_ms':7000}
    # Capture a persistent screen with multiple frames, then scan both ROIs in one decode.
    a=capture_template(source,ff,meta,[0,0,.5,1],1000,'Ölüm')
    b=item('CAMP','Killcam',(.5,0,1,1))
    assert len(a['samples'])>=1
    reports=[]
    ranges=scan_deaths(source,ff,meta,add_template(a,b),report=lambda *args:reports.append(args))
    assert ranges==[(1000,3000),(4000,6000)]
    assert reports==[('Ölüm',1000,3000),('Killcam',4000,6000)]
    original=[Segment(0,7000,event_ms=2000)]
    result,removed,conflicts=trim_deaths(original,ranges,[2000]);assert removed>0 and conflicts and any(c.start<=2000<c.end for c in result)
    assert original[0].end==7000
