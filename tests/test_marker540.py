import pytest
from core.marker_cut import MarkerCutStage
from core.edit_model import EditModel
from core.marker_stage import MarkerStage
from core.kill_review import removed_rows


def finish(stage):
    actions=[]
    while not stage.done:actions.append(stage.step())
    return actions


def test_all_splits_before_removing_and_exact_windows():
    stage=MarkerCutStage(20000,[(4000,0,1),(10000,1,2),(16000,2,3)])
    with pytest.raises(ValueError):stage.result()
    actions=finish(stage)
    assert [x.target for x in actions if x.kind=='split']==[3000,5000,9000,11000,15000,17000]
    assert [x.kind for x in actions]==['split']*6+['remove']*4
    assert [(c.start,c.end) for c in stage.result()]==[(3000,5000),(9000,11000),(15000,17000)]
    assert sum(c.duration for c in stage.result())==6000
    assert all(c.speed==1 and c.transition=='cut' and c.effect=='none' and not c.kill_badge for c in stage.result())


def test_overlap_keeps_all_marks_without_duplicate_footage():
    stage=MarkerCutStage(10000,[(4000,0,1),(4500,1,2),(5000,2,3)])
    finish(stage)
    assert stage.cuts==[3000,3500,4000,5000,5500,6000]
    assert [(c.start,c.end) for c in stage.result()]==[(3000,6000)]
    assert all(any(c.start<=t<c.end for c in stage.result()) for t,_,_ in stage.marks)


def test_no_marks_never_changes_existing_edit():
    model=EditModel();model.load(10000);model.split(0,5000);model.delete(0);before=model.snapshot()
    stage=MarkerCutStage(10000,[(500,0,2),(1000,2,1)])
    assert stage.done and stage.result() is None and stage.gaps==[]
    assert model.snapshot()==before


def test_start_end_and_source_boundaries():
    stage=MarkerCutStage(10000,[(100,0,1),(4800,1,2),(5200,0,1),(9900,1,2)], [5000]);finish(stage)
    assert stage.windows==[(0,1100),(3800,5000),(5000,6200),(8900,10000)]
    assert stage.kept==[(0,1100),(3800,6200),(8900,10000)]


def test_undo_and_cancel_safe():
    model=EditModel();model.load(10000);before=model.snapshot()
    stage=MarkerCutStage(10000,[(5000,0,1)]);stage.step()
    assert model.snapshot()==before
    finish(stage);assert model._change(stage.result(),0)
    assert model.timeline_total==2000
    assert model.undo() and model.snapshot()==before


def test_report_excluded_ranges_reviewable():
    stage=MarkerCutStage(10000,[(5000,0,1)]);finish(stage)
    gaps=removed_rows(stage.result(),10000,stage.report(),stage.marks)
    assert [(g['start'],g['end']) for g in gaps]==[(0,4000),(6000,10000)]
    assert all('gerçek kill olmadığı kesin değil' in g['reason'] for g in gaps)


def test_only_finished_marker_scan_drives_cut_stage():
    scan=MarkerStage(12000);scan.finish([(1000,0,1),(6000,1,2),(8000,2,4)])
    while not scan.ready:scan.step()
    stage=MarkerCutStage(scan.total,scan.marks);finish(stage)
    assert [(c.start,c.end) for c in stage.result()]==[(0,2000),(5000,7000)]
