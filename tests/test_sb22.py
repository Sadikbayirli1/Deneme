from core.edit_model import EditModel
from core.track_selection import split_audio, delete_audio, audio_interval

def test_independent_audio_selection():
    m=EditModel();m.load(5000)
    assert split_audio(m,0,1000)
    assert split_audio(m,0,3000)
    assert audio_interval(m.clips[0],1500)==(1000,3000)
    assert delete_audio(m,0,1500)
    assert m.clips[0].muted_ranges==[[1000,3000]]
    assert len(m.clips)==1 and m.timeline_total==5000
    assert m.undo() and m.clips[0].muted_ranges==[]

def test_audio_cuts_persistence():
    m=EditModel();m.load(5000);split_audio(m,0,1000)
    n=EditModel();n.restore(m.to_dict(),5000)
    assert n.clips[0].audio_cuts==[1000]

def test_audio_cut_boundaries():
    m=EditModel();m.load(5000)
    assert not split_audio(m,0,0)
    assert not split_audio(m,0,5000)
    assert not split_audio(m,-1,1000)
