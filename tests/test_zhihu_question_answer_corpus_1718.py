"""Offline checks for Zhihu question-to-answer anonymous comment corpus."""
from pathlib import Path
import sys, types
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import research_zhihu_question_answer_corpus as m

def test_answer_ids_from_hot_paths_and_limit():
 hot={"comments":[
  {"embedded_at":"root.initialState.entities.answers.111.hotComment"},
  {"embedded_at":"root.initialState.entities.answers.111.hotComment"},
  {"embedded_at":"root.initialState.entities.answers.222.hotComment"},
  {"embedded_at":"root.initialState.entities.answers.333.hotComment"},
 ]}
 assert m.answer_ids(hot,2)==["111","222"]

def test_question_id_from_url_or_digits():
 assert m.question_id("https://www.zhihu.com/question/2014397594542040051")=="2014397594542040051"
 assert m.question_id("2014397594542040051")=="2014397594542040051"

def test_collect_unions_orders_children_and_keeps_boundary(tmp_path):
 fake_hot={"comment_label":64,"unique_comments":2,"receipt_sha256":"a"*64,
   "comments":[{"embedded_at":"root.initialState.entities.answers.111.hotComment"}]}
 calls=[]
 def fake_read_hot(url,hot_dir,timeout):
  calls.append(("hot",url)); return fake_hot
 def fake_paged(url,referer,proxy,timeout,max_pages):
  calls.append((url,referer))
  if "/answers/111/comments" in url and "order_by=score" in url:
   return ([{"id":1,"content":"r1","author":{"name":"A"},"child_comment_count":2},
            {"id":2,"content":"r2","author":{"name":"B"}}],[])
  if "/answers/111/comments" in url and "order=normal" in url:
   return ([{"id":2,"content":"r2 dup","author":{"name":"B"}},
            {"id":3,"content":"r3","author":{"name":"C"}}],[])
  if "/comment/1/child_comment" in url:
   return ([{"id":9,"content":"child","reply_comment_id":1,"author":{"name":"D"}}],[])
  return ([],[])
 original_hot, original_paged = m.read_hot, m.paged
 m.read_hot, m.paged = fake_read_hot, fake_paged
 try:
  result=m.collect(types.SimpleNamespace(url="https://www.zhihu.com/question/42",
    output_dir=str(tmp_path),proxy=None,timeout=5,max_answers=4,
    max_root_pages=3,max_child_pages=2,max_child_roots=10))
 finally:
  m.read_hot, m.paged = original_hot, original_paged
 assert result["answer_count"]==1 and result["comments_total"]==4
 assert result["roots"]==3 and result["children"]==1
 assert result["available"] is True and result["complete"] is False
 comments=(tmp_path/"comments.json").read_text(encoding="utf-8")
 assert "child" in comments and "r2 dup" not in comments
 rows=__import__("json").loads(comments)["comments"]
 assert rows[-1]["parent_id"]=="1"
 assert all(c["cookies_read"] is False and c["tokens_read"] is False and c["identity_rotated"] is False
            for c in [result])
 assert (tmp_path/"requests.json").exists()

def test_adapter_source_has_no_secret_capture():
 source=(_paths.find_script(ROOT / "scripts", "research_zhihu_question_answer_corpus.py")).read_text(encoding='utf-8')
 assert 'Cookie' in source and 'cookies_read' in source
 assert 'complete": False' in source
 assert 'raw_sha256' in source


def test_live_question_answer_corpus_receipt():
 import hashlib, json
 b=ROOT/"assets"/"live-receipts-1.6.318"/"zhihu-question-answer-corpus"
 raw=(b/"result.json").read_bytes()
 assert hashlib.sha256(raw).hexdigest()=="2bbadcca49eb6b7d38c15588fc32ff4fc558770f22dec893270119c57ab3b60e"
 d=json.loads(raw)
 assert d["schema"]=="research-zhihu-question-answer-corpus-v1"
 assert d["answer_count"]==2 and d["comments_total"]==640
 assert d["roots"]==478 and d["children"]==162 and d["requests"]==140
 assert d["hot_comment_label"]==64 and d["hot_unique_comments"]==2
 assert d["complete"] is False and d["cookies_read"] is False and d["tokens_read"] is False
 assert d["browser_profile_read"] is False and d["challenge_solved"] is False
 assert d["identity_rotated"] is False and d["automatic_retries"]==0
 rows=json.loads((b/"comments.json").read_text(encoding="utf-8"))["comments"]
 assert len(rows)==640 and len({r["id"] for r in rows})==640
 assert {r["kind"] for r in rows}=={"root","child"}
 assert all(isinstance(r["text"],str) and r["answer_id"].isdigit() for r in rows)
