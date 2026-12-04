"""Regression tests for the reconstructed usable project."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from core.edit_model import EditModel,Segment
from core.safety_tools import safe_output
from engine.export_video import export_segments,probe_video,_atempo_filters
from engine.export_options import ExportOptions
from effects import EFFECTS,TRANSITIONS

class ModelTests(unittest.TestCase):
    def test_extreme_slow_audio_filter(self):
        self.assertEqual(_atempo_filters(0.25),'atempo=0.5,atempo=0.5000')
        self.assertEqual(_atempo_filters(4),'atempo=2.0,atempo=2.0000')
    def test_split_undo_redo_and_reorder(self):
        m=EditModel();m.load(10000)
        self.assertTrue(m.split(0,3500));self.assertEqual([(x.start,x.end) for x in m.clips],[(0,3500),(3500,10000)])
        self.assertTrue(m.reorder(0,1));self.assertEqual(m.clips[0].start,3500)
        self.assertTrue(m.undo());self.assertEqual(m.clips[0].start,0)
        self.assertTrue(m.redo());self.assertEqual(m.clips[0].start,3500)
    def test_trim_remove_range_speed_serialize(self):
        m=EditModel();m.load(10000)
        m.modify(0,speed=2.0,effect='vivid');self.assertEqual(m.timeline_total,5000)
        m.remove_range(2000,4000)
        self.assertEqual([(c.start,c.end) for c in m.clips],[(0,4000),(8000,10000)])
        r=EditModel();r.restore(m.to_dict(),10000);self.assertEqual(r.to_dict(),m.to_dict())
    def test_old_project_schema_and_style_ids(self):
        legacy={'version':1,'duration_ms':4000,'clips':[
            {'start':0,'end':1200,'effect':'sharpen','transition':'dissolve','transition_ms':300},
            {'start':1300,'end':3000,'effect':'vivid','transition':'cut','transition_ms':400}]}
        m=EditModel();m.restore(legacy,4000)
        self.assertEqual(m.clips[0].effect,'sharpen')
        self.assertEqual(m.clips[0].transition,'dissolve')

    def test_invalid_operation_does_not_mutate(self):
        m=EditModel();m.load(4500);orig=m.to_dict()
        with self.assertRaises(ValueError):m.trim(0,4000,3000)
        self.assertEqual(orig,m.to_dict())
        with self.assertRaises(ValueError):m.modify(0,effect='invalid')
        self.assertEqual(orig,m.to_dict())
    def test_clip_time_mapping(self):
        m=EditModel();m.load(10000);m.split(0,4000)
        m.modify(1,speed=2)
        self.assertEqual(m.timeline_total,7000)
        self.assertEqual(m.at_timeline(5500),(1,7000))
        self.assertEqual(m.to_timeline(1,7000),5500)

@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class RealVideoTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='pubg tıklama ı test ')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.src=self.root/'orijinal ç video.mp4'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y',
          '-f','lavfi','-i','testsrc2=size=160x90:rate=24:duration=3.5',
          '-f','lavfi','-i','sine=frequency=600:duration=3.5',
          '-c:v','libx264','-preset','ultrafast','-threads','2','-c:a','aac',
          '-shortest',str(self.src)],check=True,timeout=45)
        self.original=self.src.read_bytes()
    def test_transitions_speed_color_audio_and_safe_output(self):
        out=self.root/'çıkış.mp4'
        clips=[Segment(0,1500,effect='vivid',transition='fade',transition_ms=300),
               Segment(1600,3100,effect='bw',speed=1.25)]
        result=export_segments(self.src,clips,out,options=ExportOptions(encoder='cpu'))
        self.assertEqual(result,out)
        meta=probe_video(out)
        self.assertTrue(meta['has_audio']);self.assertGreater(meta['duration_ms'],1900)
        self.assertEqual(self.src.read_bytes(),self.original)
        with self.assertRaises(FileExistsError):export_segments(self.src,clips,out,options=ExportOptions())
    def test_intro_music_normalize_and_animated_proxy(self):
        out=self.root/'basliklı.mp4'
        music=self.root/'müzik.wav'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-f','lavfi','-i',
           'sine=frequency=220:duration=2','-y',str(music)],check=True,timeout=20)
        clips=[Segment(0,1200,effect='cool'),Segment(1300,2800,effect='cinema')]
        opts=ExportOptions(profile='proxy',encoder='cpu',music_path=str(music),
             intro_title='TAMAMLANAN MONTAJ',music_volume=.2,normalize_audio=True)
        export_segments(self.src,clips,out,options=opts)
        meta=probe_video(out)
        self.assertEqual((meta['width'],meta['height']),(640,360))
        self.assertGreater(meta['duration_ms'],4000)
        self.assertEqual(self.src.read_bytes(),self.original)
    def test_grouped_mix_of_transition_and_cut(self):
        out=self.root/'çoklu_klip.mp4'
        clips=[]
        for i in range(6):
            a=i*500
            transition='fade' if i%2==0 and i!=5 else 'cut'
            clips.append(Segment(a,a+460,transition=transition,transition_ms=180))
        export_segments(self.src,clips,out,options=ExportOptions(group_size=2,encoder='cpu'))
        self.assertTrue(probe_video(out)['has_audio'])
        self.assertGreater(probe_video(out)['duration_ms'],1900)
        self.assertEqual(self.src.read_bytes(),self.original)

    def test_quarter_speed_with_audio(self):
        out=self.root/'çeyrek_hız.mp4'
        export_segments(self.src,[Segment(0,900,speed=.25)],out,options=ExportOptions(encoder='cpu'))
        self.assertGreater(probe_video(out)['duration_ms'],3000)
        self.assertTrue(probe_video(out)['has_audio'])
        self.assertEqual(self.src.read_bytes(),self.original)

    def test_cancel_does_not_create_output(self):
        out=self.root/'cancel.mp4'
        with self.assertRaises(InterruptedError):
            export_segments(self.src,[Segment(0,1000)],out,cancel=lambda:True)
        self.assertFalse(out.exists())
        self.assertEqual(self.src.read_bytes(),self.original)

if __name__=='__main__':unittest.main()
