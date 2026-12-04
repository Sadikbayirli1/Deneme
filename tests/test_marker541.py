"""Regression checks for marker OTO routing, without requiring Qt."""
import ast
from pathlib import Path
from types import SimpleNamespace
from core.marker_stage import MarkerStage
from core.edit_model import EditModel


def method(path, cls, name):
    tree = ast.parse(Path(path).read_text(encoding='utf-8'))
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    fn = next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == name)
    env = {}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), path, 'exec'), env)
    return env[name]


def test_main_oto_explicitly_requests_cut_after_markers():
    calls = []
    window = SimpleNamespace(start_marker_scan=lambda **kw: calls.append(kw))
    method('controllers/auto_controller.py', 'AutoController', 'start_auto')(window)
    assert calls == [{'cut_after': True}]


def test_marker_default_is_read_only():
    start = method('controllers/marker_controller.py', 'MarkerController', 'start_marker_scan')
    assert start.__kwdefaults__ == {'cut_after': False}


def test_finished_read_only_scan_never_begins_cut():
    model = EditModel(); model.load(20000); model.split(0,10000)
    before = model.snapshot()
    stage = MarkerStage(model.total); stage.finish([(4000,0,1),(16000,1,2)])
    while not stage.ready: stage.step()
    completed = []
    def unexpected(*args): raise AssertionError('Read-only scan entered cut stage')
    window = SimpleNamespace(_marker_stage=lambda:stage,_marker_valid=lambda:True,
        _auto_state={'cut_after':False},timeline=SimpleNamespace(),
        _begin_marker_cut=unexpected,_finish_marker_scan=lambda s: completed.extend(s.marks))
    method('controllers/marker_controller.py','MarkerController','_marker_step')(window)
    assert completed == [(4000,0,1),(16000,1,2)] and model.snapshot()==before


def test_explicit_markers_only_menu_remains_read_only():
    calls = []
    window = SimpleNamespace(start_marker_scan=lambda **kw: calls.append(kw))
    method('controllers/auto_controller.py', 'AutoController', 'start_markers_only')(window)
    assert calls == [{'cut_after': False}]


def test_finished_auto_scan_begins_cut_after_all_markers():
    stage = MarkerStage(20000)
    stage.finish([(4000,0,1),(16000,1,2)])
    while not stage.ready: stage.step()
    started=[]
    window=SimpleNamespace(_marker_stage=lambda:stage,_marker_valid=lambda:True,
        _auto_state={'cut_after':True},timeline=SimpleNamespace(),
        _begin_marker_cut=lambda s:started.extend(s.marks),
        _finish_marker_scan=lambda s:None)
    method('controllers/marker_controller.py','MarkerController','_marker_step')(window)
    assert started == [(4000,0,1),(16000,1,2)]


def test_zero_marks_auto_never_begins_cut():
    stage=MarkerStage(10000);stage.finish([])
    completed=[]
    def unexpected(*args): raise AssertionError('No marks must not trigger cutting')
    window=SimpleNamespace(_marker_stage=lambda:stage,_marker_valid=lambda:True,
        _auto_state={'cut_after':True},timeline=SimpleNamespace(),
        _begin_marker_cut=unexpected,_finish_marker_scan=lambda s:completed.append(s.ready))
    method('controllers/marker_controller.py','MarkerController','_marker_step')(window)
    assert completed == [True]
