import unittest
from core.edit_model import Segment,EditModel
from core.smart_transition import suggest_transitions,mute_interval
from engine.export_options import ExportOptions
class SB20(unittest.TestCase):
    def test_transition_energy(self):
        a=[Segment(0,2000),Segment(4000,6000)]
        self.assertEqual(suggest_transitions(a,[.9]*60,6000)[0].transition,'cut')
        self.assertEqual(suggest_transitions(a,[.1]*60,6000)[0].transition,'cut')
        self.assertEqual(a[0].transition,'cut')
    def test_no_transition_short_or_adjacent(self):
        self.assertEqual(suggest_transitions([Segment(0,200),Segment(4000,6000)])[0].transition,'cut')
        self.assertEqual(suggest_transitions([Segment(0,2000),Segment(2000,4000)])[0].transition,'cut')
    def test_audio_only(self):
        m=EditModel();m.load(5000);m.modify(0,muted_ranges=mute_interval(m.clips[0],1000,2000))
        self.assertEqual(m.timeline_total,5000);self.assertEqual(m.clips[0].muted_ranges,[[1000,2000]])
        m.undo();self.assertEqual(m.clips[0].muted_ranges,[])
    def test_music_offset(self):
        self.assertEqual(ExportOptions(music_offset_ms=1234).validate().music_offset_ms,1234)
        with self.assertRaises(ValueError):ExportOptions(music_offset_ms=-1).validate()
