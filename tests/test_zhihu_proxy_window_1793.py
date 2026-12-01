from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
def _load(name, rel):
    spec=importlib.util.spec_from_file_location(name,ROOT/rel)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod
def test_zhihu_proxy_window_receipt():
    mod=_load('zh1793','scripts/research_zhihu_proxy_window_1793.py')
    r=mod.load(); assert r['files']>=8 and r['unique_comments']==842 and r['boundary_confirmed']
def test_zhihu_pause_option_exists():
    text=(ROOT/'scripts/research_zhihu_question_answer_corpus.py').read_text(encoding='utf-8')
    assert '--pause-seconds' in text and 'pause_seconds' in text
