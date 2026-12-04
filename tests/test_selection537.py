"""V5.37: tight pacing must not trade away verified events or unknown footage."""
from copy import deepcopy
import pytest
from core.auto_director import Signals, build_plan, validate_settings
from core.auto_team import DirectorSession
from core.selection_policy import quiet_ranges, event_action_score, short_selection, subtract
from core.edit_model import Segment
from engine.export_options import ExportOptions


def signal(total=30000, m=.015, a=.01):
    return Signals(motion=[m]*(total//250),audio=[a]*(total//250))


def run(s, events=(), cfg=None, vertical=False, total=30000, original=None, scope=0):
    return DirectorSession(total,events,s,validate_settings(cfg or {}),original or [Segment(0,total)],ExportOptions(),vertical,scope_start=scope).run()


def covered(result,a,b):
    return not subtract([(a,b)],[(c.start,c.end) for c in result.clips])


@pytest.mark.parametrize('vertical',[False,True])
def test_low_motion_cleanup_never_starts_without_permission_or_kill(vertical):
    s=signal();s.motion[48]=.9;s.audio[48]=.9
    original=[Segment(1000,16000),Segment(22000,30000)]
    r=run(s,original=original,vertical=vertical)
    assert [(c.start,c.end) for c in r.clips]==[(c.start,c.end) for c in original]
    assert not r.fallback and not r.candidate_kept


def test_typical_six_second_kill_clips_and_more_quiet_cleanup():
    s=signal()
    r=run(s,[(7000,0,1),(21000,1,2)])
    assert [(c.start,c.end) for c in r.clips]==[(4500,10500),(18500,24500)]
    assert all(c.speed==1 and c.transition=='cut' for c in r.clips)
    assert any('2/2 klip 3–7 sn' in line for line in r.report())


def test_strong_fire_and_motion_only_keep_context_without_fake_events():
    s=signal();s.audio[60]=.5;s.motion[92]=.2
    r=run(s,[(5000,0,1)])
    assert covered(r,14250,16000) and covered(r,22250,24000)
    assert covered(r,2500,8500)
    assert not r.candidate_kept and not r.fallback


def test_silence_user_threshold_and_missing_signal_remain_safe():
    s=signal()
    assert quiet_ranges(s,0,30000,{},[])==[(0,30000)]
    assert not quiet_ranges(s,0,30000,{'threshold':-50},[])
    s.audio=s.audio[:40]
    r=run(s,[(5000,0,1)])
    assert covered(r,10000,30000)


def test_short_prefers_joint_sustained_action_not_separate_peaks():
    s=signal(45000)
    # First kill has two unrelated peaks, second has sustained joint action.
    s.motion[18]=1.;s.audio[22]=1.
    for i in range(78,84):s.motion[i]=.22;s.audio[i]=.45
    s.motion[140]=.21;s.audio[140]=.42
    ev=[(5000,0,1),(20000,1,2),(35000,2,3)]
    r=run(s,ev,{'short_seconds':15},True,45000)
    assert r.covered_times()=={20000,35000}
    assert all(c.duration==6000 for c in r.clips)
    assert any(line.startswith('OLAY DIŞARIDA | 5000 |') and 'aksiyon puanı' in line for line in r.report())
    assert event_action_score(s,20000,17500,23500)>event_action_score(s,5000,2500,8500)


def test_confirmed_short_window_has_priority_over_louder_candidate():
    s=signal();s.motion[80]=.9;s.audio[80]=.9
    p=build_plan(30000,[(5000,0,1)],s,dict(validate_settings({'use_candidates':True}),short_seconds=8),True)
    assert [(c.start,c.end) for c in p.clips]==[(2500,8500)]
    assert not p.fallback


def test_short_window_closes_over_incidental_kill_guard():
    s=signal();s.motion[20]=.7;s.audio[20]=.7
    events=[(5000,2500,8500),(7250,4750,10750),(20000,17500,23500)]
    assert short_selection(events,{5000,7250,20000},s,6000)==[(17500,23500)]
    selected=short_selection(events,{5000,7250,20000},s,10000)
    assert selected==[(2500,10750)]


def test_short_no_full_window_fits_preserves_source_and_reports_no_fallback():
    s=signal();s.motion[40]=.9;s.audio[40]=.9
    p=build_plan(30000,[],s,dict(validate_settings({'use_candidates':True}),short_seconds=3),True)
    assert not p.removed and not p.fallback
    assert p.report[0]=='Fallback aday seçimi: kullanılmadı.'


def test_death_is_removed_before_style_even_with_kill_conflict():
    s=signal();s.death_ranges=[(6000,12000),(18000,20000)]
    r=run(s,[(7000,0,1)])
    assert covered(r,6650,7350)
    assert r.death_removed_count==2 and r.death_removed_ms==7300
    assert not any(c.transition!='cut' for c in r.clips)
    assert any('2 eşleşen aralıktan 7.30 sn' in line for line in r.report())


def test_scoped_new_source_does_not_change_prior_edit():
    s=signal();old=Segment(2000,6000,effect='vivid',speed=.9);original=[old,Segment(15000,30000)];copy=deepcopy(original)
    r=run(s,[(16000,0,1)],original=original,scope=15000)
    assert r.clips[0]==old and original==copy
    assert all(c.start>=15000 for c in r.clips[1:])
    assert covered(r,15000,19500)


def test_short_exclusion_reason_present_even_if_original_lacks_that_event():
    s=signal();s.motion[80]=.9;s.audio[80]=.9
    r=run(s,[(5000,0,1),(12000,1,2),(20000,2,3)],{'short_seconds':15},True,original=[Segment(18000,25000)])
    for t in {5000,12000,20000}-r.covered_times():
        assert any(line.startswith(f'OLAY DIŞARIDA | {t} |') and 'aksiyon puanı' in line for line in r.report())
