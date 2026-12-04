import shutil, subprocess, wave, math
from pathlib import Path
from array import array
import pytest
from core.edit_model import Segment
from core.auto_director import Signals,build_plan,validate_settings
from core.sound_design import cue_points,render_cues,synth
from core.audio_events import fingerprint,match
from core.rhythm import detect_onsets
from core.subtitle_tools import write_srt
from core.publish_pack import create_pack
from engine.export_video import export_segments,probe_video
from engine.export_options import ExportOptions

FF=shutil.which('ffmpeg');FP=shutil.which('ffprobe')

def test_audio_template_and_reject():
    import numpy as np
    template=np.asarray(synth('kill'));source=np.concatenate([np.zeros(3200),template,np.zeros(3200)])
    assert any(abs(t-400)<60 for t,s in match(fingerprint(source),fingerprint(template)))
    assert not match(fingerprint(np.zeros(8000)),fingerprint(template))

def test_sfx_timing_and_limit(tmp_path):
    clips=[Segment(1000,3000,transition='smoothleft',transition_ms=300,event_ms=1500),Segment(5000,7000,event_ms=5500)]
    cues=cue_points(clips);assert (500,'kill') in cues and (2200,'kill') not in cues # whoosh suppresses nearby second cue
    p=render_cues(tmp_path/'fx.wav',cues,3700)
    with wave.open(str(p),'rb') as f:
        a=array('h');a.frombytes(f.readframes(f.getnframes()));assert f.getnframes()==59200
    assert max(map(abs,a[:4000]))==0 and max(map(abs,a[8000:12000]))>100

def test_template_only_is_candidate_and_crop():
    s=Signals(motion=[.03]*60,light=[.5]*60,color=[.3]*60,audio=[.05]*60,motion_x=[.7]*60,sound_hits=[(4000,.94)])
    p=build_plan(15000,[],s,validate_settings({"strict_kills":False}),True)
    assert p.events==0 and not p.removed and not p.candidate_times
    assert not build_plan(15000,[],s,validate_settings({"use_candidates":True}),True).removed
    s.motion[16]=.3;s.audio[16]=.8
    p=build_plan(15000,[],s,validate_settings({"use_candidates":True}),True)
    assert p.events==0 and p.removed and any(c.start<=4000<c.end for c in p.clips)
    assert all(abs(c.crop_x-.7)<.001 and c.event_ms==-1 for c in p.clips)

def test_quiet_music_onset():
    a=array('h',[0]*8000)
    for i in range(160,640):a[i]=int(40*math.sin(i*.3))
    assert detect_onsets(a)

def test_srt_unicode(tmp_path):
    p=write_srt([(0.3,1.25,'Çok iyi!')],tmp_path/'out.srt');assert '00:00:00,300 --> 00:00:01,250' in p.read_text() and 'Çok iyi!' in p.read_text()
    with pytest.raises(FileExistsError):write_srt([],p)

@pytest.fixture
def src(tmp_path):
    if not FF or not FP:pytest.skip('FFmpeg gerekli')
    p=tmp_path/'oyun.mp4';subprocess.run([FF,'-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=30000/1001:duration=3','-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t','3','-c:v','libx264','-threads','2','-c:a','aac',str(p)],check=True);return p

def test_real_output_color_fps_sfx_badge(src,tmp_path):
    p=tmp_path/'out.mp4';clips=[Segment(0,1100,transition='fade',transition_ms=200,event_ms=500,kill_badge=True),Segment(1300,2600,effect='punch')]
    export_segments(src,clips,p,options=ExportOptions(encoder='cpu',sfx=True,sfx_volume=.8))
    m=probe_video(p);assert abs(m['fps']-30000/1001)<.01 and m['color_space']=='bt709' and m['color_transfer']=='bt709'
    raw=subprocess.check_output([FF,'-v','error','-i',str(p),'-vn','-ac','1','-ar','8000','-f','s16le','-']);a=array('h');a.frombytes(raw)
    assert max(map(abs,a[4000:5500]))>100 and max(map(abs,a[:2500]))<50

def test_real_lut_subtitle_proxy(src,tmp_path):
    lut=tmp_path/'identity.cube';lut.write_text('LUT_3D_SIZE 2\n0 0 0\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1\n');srt=write_srt([(0,.8,'Merhaba')],tmp_path/'text.srt')
    out=tmp_path/'proxy.mp4';export_segments(src,[Segment(0,1000,crop_x=.7)],out,options=ExportOptions(profile='proxy_vertical',encoder='cpu',vertical_mode='action',lut_path=str(lut),subtitles_path=str(srt)))
    assert (probe_video(out)['width'],probe_video(out)['height'])==(360,640)

def test_publish_pack(src,tmp_path):
    a,b=create_pack(src,tmp_path,1000,'PUBG');assert a.is_file() and 'PUBG' in b.read_text()
    with pytest.raises(FileExistsError):create_pack(src,tmp_path,1000,'PUBG')

def test_real_hdr_tonemap(tmp_path):
    if not FF or not FP:pytest.skip('FFmpeg gerekli')
    src=tmp_path/'pq.mp4';out=tmp_path/'sdr.mp4'
    subprocess.run([FF,'-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=24:duration=1','-vf','format=yuv420p10le,setparams=range=limited:color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc','-c:v','libx265','-x265-params','pools=1:frame-threads=1:log-level=error','-threads','2','-color_primaries','bt2020','-color_trc','smpte2084','-colorspace','bt2020nc',str(src)],check=True,timeout=30)
    assert probe_video(src)['color_transfer']=='smpte2084'
    export_segments(src,[Segment(0,900)],out,options=ExportOptions(encoder='cpu'));m=probe_video(out);assert m['color_transfer']=='bt709' and m['color_primaries']=='bt709'

def test_non_aggressive_event_preserves_natural_speed():
    s=Signals(motion=[.04]*48,light=[.5]*48,color=[.4]*48,audio=[.3]*48)
    p=build_plan(12000,[(5000,0,1)],s,validate_settings({'style':'Sinematik','before':2,'after':2,'flow':False}))
    assert all(c.speed==1 and not c.kill_badge for c in p.clips)
    assert any(c.start<=5000<c.end for c in p.clips)
    assert all(c.validate(12000) for c in p.clips)

def test_event_ducking_and_motion_interp(src,tmp_path):
    music=tmp_path/'music.wav';out=tmp_path/'ramp.mp4'
    subprocess.run([FF,'-v','error','-y','-f','lavfi','-i','sine=frequency=440:duration=3',str(music)],check=True)
    export_segments(src,[Segment(0,1600,event_ms=700,speed=.8)],out,options=ExportOptions(encoder='cpu',music_path=str(music),duck_music=True,cleanup_audio=True,motion_interp=True))
    assert probe_video(out)['duration_ms']>=1900
