"""Technical metrics automatic; semantic grades require an explicitly labeled review."""
from pathlib import Path
import json,re,math,html,statistics
RUBRIC=dict(version='NAT50-v1-generous-partial-credit',content_max=4,faithfulness_max=3,relevance_max=2,citation_max=1,pass_threshold=6,minimum_content=2,minimum_faithfulness=1,critical_error_overrides_pass=True)
def read(p):return json.loads(Path(p).read_text())
def write(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
def percentile(v,p):
 if not v:return None
 a=sorted(v);k=(len(a)-1)*p;i=int(k);return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(k-i)
def cite_ids(text):
 return {n for g in re.findall(r'\[((?:\d+\s*[,;]?\s*)+)\]',text) for n in re.findall(r'\d+',g)}
def human_grade(item):
 if item is None or not item.get('reviewer','').strip():return None
 keys={'content':4,'faithfulness':3,'relevance':2,'citation':1}
 if any(type(item.get(k)) is not int or not 0<=item[k]<=m for k,m in keys.items()) or type(item.get('critical_error')) is not bool:return None
 if item['critical_error'] and not item.get('notes','').strip():raise ValueError('CRITICAL_ERROR_NEEDS_EVIDENCE_NOTE')
 score=sum(item[k] for k in keys);passed=score>=6 and item['content']>=2 and item['faithfulness']>=1 and not item['critical_error']
 return dict(score=score,passed=passed,reviewer=item['reviewer'],critical_error=item['critical_error'])
def score(work,gold_path,questions_path,manual_path=None):
 work=Path(work);gold={q['case_key']:q for q in read(gold_path)};configured=read(questions_path);rows=read(work/'RESULTS.json') if (work/'RESULTS.json').exists() else []
 manual={r['case_key']:r for r in read(manual_path)} if manual_path and Path(manual_path).exists() else {};cases=[]
 for r in rows:
  q=gold[r['case_key']]
  if q['question']!=r['question']:raise ValueError('QUESTION_GOLD_MISMATCH')
  data=r.get('result',{}).get('data',{});chunks=data.get('chunks',[]);anchors={e['file_path'] for e in q['evidence']};ranked=r.get('retrieval_ranked',[])
  technical={f'hit_at_{k}':any(c.get('file_path') in anchors for c in ranked[:k]) if q['retrieval_scored'] else None for k in [5,10]}
  ids={str(c.get('reference_id','')) for c in chunks}|{str(c.get('reference_id','')) for c in data.get('references',[])};ids.discard('');cited=cite_ids(r.get('answer',''))
  cases.append(dict(case_key=r['case_key'],split=q['split'],group=q['group'],status=r['status'],elapsed_seconds=r.get('elapsed_seconds'),**technical,cited_numeric_ids=sorted(cited),valid_numeric_ids=sorted(cited&ids),unknown_numeric_ids=sorted(cited-ids),human=human_grade(manual.get(r['case_key']))))
 def aggregate(selected,expected):
  retrieved=[x for x in selected if x['hit_at_5'] is not None];reviewed=[x for x in selected if x['human'] is not None];timed=[x['elapsed_seconds'] for x in selected if x.get('elapsed_seconds') is not None];cited=sum(len(x['cited_numeric_ids']) for x in selected);valid=sum(len(x['valid_numeric_ids']) for x in selected)
  return dict(configured=expected,recorded=len(selected),api_or_case_errors=sum(x['status']=='ERROR' for x in selected),error_rate_among_recorded=sum(x['status']=='ERROR' for x in selected)/len(selected) if selected else None,hit_at_5=sum(x['hit_at_5'] for x in retrieved)/len(retrieved) if retrieved else None,hit_at_10=sum(x['hit_at_10'] for x in retrieved)/len(retrieved) if retrieved else None,retrieval_scored_cases=len(retrieved),latency_median_seconds=statistics.median(timed) if timed else None,latency_p95_seconds=percentile(timed,.95),numeric_reference_id_validity=valid/cited if cited else None,human_reviewed=len(reviewed),human_review_coverage=len(reviewed)/expected if expected else None,mean_score_on_reviewed=statistics.mean(x['human']['score'] for x in reviewed) if reviewed else None,pass_count_on_reviewed=sum(x['human']['passed'] for x in reviewed),pass_rate_on_reviewed=sum(x['human']['passed'] for x in reviewed)/len(reviewed) if reviewed else None,full_set_pass_rate=sum(x['human']['passed'] for x in reviewed)/expected if expected and len(reviewed)==expected else None,faithfulness_or_citation_semantic_accuracy_automatic=None)
 report=dict(rubric=RUBRIC,metric_limits='Hit is annotated-page presence in the FIX1 hybrid full-page rank; anchors are not exhaustive, not proof the answer is correct. Baseline uses chunk ranks, a different retrieval unit. Numeric ID validity is not citation support accuracy. Model self-verification is not a content grade. No automatic medical/content PASS. Legacy human_* keys mean explicit reviewer fields; AI-assisted grades must label reviewer as AI, not human.',overall=aggregate(cases,len(configured)),by_split={s:aggregate([x for x in cases if x['split']==s],sum(q['split']==s for q in configured)) for s in ['dev','test']},by_group={g:aggregate([x for x in cases if x['group']==g],sum(q['group']==g for q in configured)) for g in sorted({q['group'] for q in configured})},cases=cases)
 write(work/'METRICS.json',report)
 template=[dict(case_key=q['case_key'],reviewer='',content=None,faithfulness=None,relevance=None,citation=None,critical_error=None,notes='') for q in configured]
 if not (work/'MANUAL_REVIEW.json').exists():write(work/'MANUAL_REVIEW.json',template)
 esc=html.escape;htmlparts=['<!doctype html><html lang="vi"><meta charset="utf-8"><title>GD09 Review</title><style>body{max-width:1100px;margin:auto;padding:24px;font:16px/1.7 system-ui}pre{white-space:pre-wrap}article{border-top:1px solid #ccc}</style><h1>RAGDongY — đánh giá 50 câu tự nhiên</h1><p>Điểm nội dung chưa có nếu chưa chấm thủ công. Hit trang và nguồn ID hợp lệ không chứng minh câu trả lời đúng.</p><pre>'+esc(json.dumps(report['overall'],ensure_ascii=False,indent=2))+'</pre>']
 for r in rows:
  q=gold[r['case_key']];htmlparts+=['<article><h2>'+esc(q['case_key']+' '+q['question'])+'</h2><pre>'+esc(r.get('answer',''))+'</pre><details><summary>Checklist và bằng chứng tham chiếu</summary><ul>'+''.join('<li>'+esc(p)+'</li>' for p in q['required_points'])+'</ul>']
  for e in q['evidence']:htmlparts+=['<details><summary>'+esc(e['title'])+' trang '+str(e['page'])+'</summary><pre>'+esc(e['text'])+'</pre></details>']
  htmlparts+=['</details><details><summary>Ngữ cảnh thực tế model nhận</summary><pre>'+esc(json.dumps(r.get('result',{}),ensure_ascii=False,indent=2))+'</pre></details></article>']
 (work/'REVIEW.html').write_text(''.join(htmlparts)+'</html>');return report
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--work',required=True);p.add_argument('--gold',default=str(Path(__file__).parent/'GOLD_NATURAL50.json'));p.add_argument('--questions',default=str(Path(__file__).parent/'QUESTIONS_ONLY50.json'));p.add_argument('--manual');a=p.parse_args();print(json.dumps(score(a.work,a.gold,a.questions,a.manual)['overall'],indent=2))
