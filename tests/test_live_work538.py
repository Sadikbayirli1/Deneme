from copy import deepcopy
from core.live_work import task_frames, action_evidence, removal_evidence
from core.edit_model import Segment, EditModel
from core.auto_director import Signals, validate_settings
from core.auto_team import DirectorSession
from core.kill_review import rows
from engine.export_options import ExportOptions


def record(agent='cut', key='select', **kw):
    return dict(agent=agent, key=key, label='Test görevi', detail='Gerçek görev sonucu', **kw)


def test_split_remove_and_final_join_are_exact():
    before=[Segment(0,20000)]
    after=[Segment(0,4000),Segment(6000,12000),Segment(16000,20000)]
    frames=list(task_frames(before,after,record(),[(4000,6000,'Sessiz'),(12000,16000,'Ölüm')]))
    assert [f.phase for f in frames]==['split','split','remove','split','split','remove','join']
    assert frames[0].target==4000 and frames[1].target==5999
    assert [(c.start,c.end) for c in frames[1].clips]==[(0,4000),(4000,6000),(6000,20000)]
    assert [(c.start,c.end) for c in frames[2].clips]==[(0,4000),(6000,20000)]
    assert 'Ölüm' in frames[5].detail
    assert frames[-1].clips==after and before==[Segment(0,20000)]


def test_no_changes_does_not_invent_cut_or_seek():
    clips=[Segment(1000,9000)]
    f,=task_frames(clips,clips,record('fx','accent'))
    assert f.phase=='check' and f.target is None and f.span is None
    assert 'Klip değişikliği yok' in f.detail
    f,=task_frames(clips,clips,record('audio','gain',option_changes=1))
    assert 'Çıktı ayarı değişti' in f.detail


def test_per_clip_changes_not_fabricated_and_order_preserved():
    old=[Segment(8000,12000),Segment(1000,6000)]
    new=deepcopy(old);new[0].color_effect='soft_lift';new[1].color_effect='soft_vivid'
    a,b=task_frames(old,new,record('color','shadow'))
    assert a.phase==b.phase=='change' and a.agent=='color'
    assert a.clips[1]==old[1] and b.clips==new
    assert 'soft_lift' in a.detail and a.target==10000
    f,=task_frames(old,list(reversed(old)),record())
    assert f.phase=='join' and f.clips==list(reversed(old))


def test_very_short_actual_trim_visible_not_exported_as_invalid_clip():
    old=[Segment(0,5000)];new=[Segment(25,5000)]
    frames=list(task_frames(old,new,record()))
    assert frames[2].span==(0,25) and frames[-1].clips==new
    for c in frames[-1].clips:c.validate(5000)


def test_replay_is_read_only_and_pause_iterator_keeps_next_step():
    model=EditModel();model.load(16000);snapshot=model.snapshot()
    it=task_frames(model.clips,[Segment(4000,10000)],record())
    first=next(it);assert first.phase=='split';assert model.snapshot()==snapshot
    second=next(it);assert second.phase=='split' and second.target==3999
    assert list(it)[-1].clips==[Segment(4000,10000)] and model.snapshot()==snapshot


def test_director_replay_matches_every_actual_task_preserves_source_and_kills():
    total=30000;original=[Segment(0,total)]
    s=Signals(motion=[.01]*120,audio=[.01]*120,light=[.15]*120,death_ranges=[(13000,16000)])
    events=[(7000,0,1),(21000,1,2)]
    r=DirectorSession(total,events,s,validate_settings({}),original,ExportOptions())
    seen=set()
    while not r.finished:
        old=deepcopy(r.clips);rec=r.step();frames=list(task_frames(old,r.clips,rec,r.range_decisions,s,r.settings))
        assert frames[-1].clips==r.clips
        seen.add(frames[-1].agent)
    r.validate_final();assert len(seen)==6 and r.covered_times()=={7000,21000}
    assert original==[Segment(0,total)] and not any(c.start<16000 and c.end>13000 for c in r.clips)


def test_zero_kills_no_opt_in_no_fake_removal():
    s=Signals(motion=[.8]*80,audio=[.8]*80)
    r=DirectorSession(20000,[],s,validate_settings({}),[Segment(0,20000)],ExportOptions())
    while not r.finished:
        old=deepcopy(r.clips);rec=r.step()
        assert all(f.phase!='remove' for f in task_frames(old,r.clips,rec))
    assert not r.fallback


def test_score_explains_actual_evidence_not_beauty_or_confidence():
    s=Signals(motion=[.20]*80,audio=[.4]*80)
    events=[(5000,0,1),(15000,1,2)];clips=[Segment(2500,8500)]
    lines=action_evidence(events,s,validate_settings({}),20000,clips)
    assert len(lines)==2 and '1.000/1' in lines[0] and 'güzellik veya kill güveni değil' in lines[0]
    review=rows(events,lines,clips,{},True)
    assert 'aksiyon puanı' in review[0]['reason'] and not review[1]['included']
    assert 'kurgu dışında' in review[1]['reason']
    assert 'Tam ses/hareket ölçümü yok' in removal_evidence(Signals(),0,1000,{})
