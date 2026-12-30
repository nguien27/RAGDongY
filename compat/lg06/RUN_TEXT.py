"""LG06_TEXT: official native naive retrieval, imported text chunks only."""
from pathlib import Path
import argparse,asyncio,collections,fcntl,hashlib,html,json,os,re,time,traceback,zipfile
# Must precede the first import of LightRAG.
os.environ.setdefault('LIGHTRAG_ADMIN_WRITE_MAX_HOLD_SECONDS','7200')
from common import ROOT,read,write,digest,file_hash,verify
from native_runtime import Model,Embeddings
from text_corpus import load_pages,make_chunks,POLICY
import model_backend as M
import semantic_index as E5

ENGINE_CONFIG=dict(chunk_token_size=600,chunk_overlap_token_size=100,entity_extract_max_gleaning=0,llm_model_max_async=1,max_parallel_insert=1,embedding_func_max_async=1,embedding_batch_num=16,default_llm_timeout=660,enable_llm_cache=True)
QUERY_CONFIG=dict(mode='naive',stream=False,top_k=32,chunk_top_k=20,max_total_tokens=8000,enable_rerank=False,include_references=True,response_type='Tiếng Việt; chọn một đáp án rồi giải thích ngắn, dẫn nguồn')
USER_PROMPT='Trả lời bằng tiếng Việt tự nhiên, tập trung giải thích Đông y. Chỉ dùng các tài liệu trong ngữ cảnh, dẫn nguồn cho nhận định. Giữ đúng bệnh/chứng, thể, tên bài, vị thuốc và kỹ thuật. Không tự chẩn đoán hoặc kê đơn cho cá nhân từ vài biểu hiện. Không suy công dụng vị đơn từ việc có mặt trong bài thuốc. Thiếu thông tin thì nói rõ giới hạn của các đoạn tìm được. Với câu có các lựa chọn A–E, mở đầu đúng định dạng "Đáp án: X" (thay X bằng một chữ A–E), sau đó giải thích ngắn và trích [số nguồn]. Nếu chưa đủ chứng cứ để chọn, ghi "Chưa đủ chứng cứ". Không đoán đáp án để có điểm. Tối đa khoảng 200 từ.'
RESULT_NAME='RAGDONGY_LG06_TEXT_RESULT.zip'

def pack(work):
 target=work.parent/RESULT_NAME;temp=target.with_suffix('.tmp')
 with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(work.rglob('*')):
   if not p.is_file() or any(part=='db' or part.startswith('db_failed_') or part=='embedding_cache' for part in p.relative_to(work).parts) or p.suffix not in {'.json','.jsonl','.html','.txt','.log'}:continue
   z.write(p,p.relative_to(work))
 temp.replace(target)

def technical_checks(result,answer):
 data=result.get('data',{});refs={str(r.get('reference_id',r.get('id',''))) for r in data.get('references',[])}|{str(c.get('reference_id','')) for c in data.get('chunks',[])};refs.discard('')
 cited=set(re.findall(r'\[(\d+)\]',answer));issues=[]
 if refs and answer.strip() and not cited:issues.append('NO_NUMERIC_SOURCE_CITATION')
 if cited-refs:issues.append('UNKNOWN_NUMERIC_CITATION')
 return dict(retrieved_chunks=len(data.get('chunks',[])),reference_ids=sorted(refs),cited_reference_ids=sorted(cited),format_flags=issues,semantic_grade=None)

def native_response(result):
 response=result.get('llm_response',{});answer=response.get('content') or '';generated=response.get('llm_generated') is True;canned=response.get('llm_generated') is False and bool(answer.strip())
 if (result.get('status')!='success' and not canned) or not answer.strip():raise RuntimeError('NATIVE_QUERY_FAILED:'+str(result.get('message')))
 return answer,generated

def choice_from_answer(answer):
 # Parse only an explicit choice at the start, never a cited paragraph or the gold.
 match=re.match(r'^\s*(?:\*\*)?Đáp án\s*:\s*(?:\*\*)?\s*([A-E])\b',answer,flags=re.I)
 return match[1].upper() if match else None

def evaluate(work,rows,questions):
 # This function runs AFTER model calls. The generator never reads these keys.
 key_path=ROOT/'EVAL_KEYS_ONLY.json';keys={q['case_key']:q for q in read(key_path)} if key_path.exists() else {}
 default={q['case_key']:q['question'] for q in read(ROOT/'QUESTIONS_DEV20.json')};scores=[]
 for r in rows:
  k=keys.get(r['case_key']) if default.get(r['case_key'])==r['question'] else None
  chosen=choice_from_answer(r.get('answer',''));correct=(chosen==k['expected_choice']) if k else None
  scores.append(dict(case_key=r['case_key'],chosen=chosen,expected=k['expected_choice'] if k else None,choice_correct=correct,native_key_provenance=k,source_format_flags=r.get('technical_checks',{}).get('format_flags',[]),full_content_pass=None))
 n=sum(s['choice_correct'] is not None for s in scores);correct=sum(s['choice_correct'] is True for s in scores)
 evaluation=dict(scope='MCQ agreement with textbook answer key only; source support and correctness of explanations require review',configured=len(questions),scored=n,correct_choice=correct,choice_accuracy=correct/n if n else None,missing_explicit_choice=sum(s['chosen'] is None for s in scores),clinical_pass_count=None,cases=scores)
 write(work/'EVALUATION.json',evaluation);return evaluation

def review(work,rows,evaluation):
 esc=html.escape;parts=['<!doctype html><html lang="vi"><meta charset="utf-8"><title>RAGDongY LG06_TEXT</title><style>body{max-width:1100px;margin:auto;padding:24px;font:17px/1.6 system-ui}pre{white-space:pre-wrap;overflow-wrap:anywhere}article{border-top:1px solid #ccc;padding-top:20px}</style><h1>RAGDongY LG06_TEXT</h1><p>Text-only, naive; không KG. Điểm trắc nghiệm so với đáp án sách không phải số câu đạt toàn bộ yêu cầu nội dung.</p>']
 scores={s['case_key']:s for s in evaluation['cases']}
 for r in rows:
  s=scores[r['case_key']];parts+=['<article><h2>'+esc(r['case_key'])+'</h2><pre>'+esc(r['question'])+'</pre><h3>Trả lời</h3><pre>'+esc(r.get('answer',''))+'</pre><p>'+esc(r['status'])+' | Chọn: '+esc(str(s['chosen']))+' | Khóa sách: '+esc(str(s['expected']))+'</p><details><summary>Ngữ cảnh thực tế và liên kết nguồn</summary><pre>'+esc(json.dumps(r.get('result',{}),ensure_ascii=False,indent=2))+'</pre><pre>'+esc(json.dumps(r.get('retrieved_sources',[]),ensure_ascii=False,indent=2))+'</pre></details></article>']
 parts.append('</html>');(work/'REVIEW_TEXT.html').write_text(''.join(parts))
 write(work/'MANUAL_REVIEW_TEMPLATE.json',dict(clinical_pass_count=None,cases=[dict(case_key=r['case_key'],directly_answers=None,faithful_to_retrieved_text=None,explanation_correct=None,citations_support_answer=None,full_content_pass=None,notes='') for r in rows]))

async def heartbeat(work,summary,model,emb,started):
 last_pack=0
 try:
  while True:
   await asyncio.sleep(20);summary.update(elapsed_seconds=time.monotonic()-started,new_model_calls=model.calls,new_model_responses=model.completed,embedding_new=emb.new,embedding_cached=emb.cached,embedding_truncated=emb.truncated);write(work/'SUMMARY.json',summary);print('RUN_PROGRESS',summary['phase'],'calls',model.calls,'completed',model.completed,flush=True)
   if time.monotonic()-last_pack>=120:pack(work);last_pack=time.monotonic()
 except asyncio.CancelledError:pass

async def run(args,corpus_path=None):
 from lightrag import LightRAG,QueryParam
 from lightrag.utils import EmbeddingFunc,sanitize_text_for_encoding,compute_mdhash_id
 tool=verify();work=Path(args.work_root).resolve();work.mkdir(parents=True,exist_ok=True)
 if work==ROOT or work.is_relative_to(ROOT) or ROOT.is_relative_to(work):raise ValueError('STATE_MUST_BE_OUTSIDE_TOOL')
 lockfile=(work/'RUN.lock').open('a')
 try:fcntl.flock(lockfile,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:lockfile.close();raise RuntimeError('WORKER_ALREADY_RUNNING')
 questions=read(Path(args.questions) if args.questions else ROOT/'QUESTIONS_DEV20.json')
 if not questions or any(set(q)!={'case_key','question'} or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',q['case_key']) for q in questions) or len({q['case_key'] for q in questions})!=len(questions):raise ValueError('INVALID_QUESTIONS')
 pages=load_pages(corpus_path);identity=dict(format='RAGDONGY_LG06_TEXT',tool=tool,upstream=read(ROOT/'UPSTREAM_PIN.json'),data_pin=read(ROOT/'DATA_PIN.json'),corpus_sha256=file_hash(corpus_path or ROOT/'CORPUS_PAGES.json'),questions=digest(questions),model=M.MODEL,model_digest=M.MODEL_DIGEST,model_options=M.OPTIONS,e5_pin=E5.PIN,engine_config=ENGINE_CONFIG,query_config=QUERY_CONFIG,user_prompt=USER_PROMPT,chunk_policy=POLICY,ingestion='text_chunks_only_no_entities_no_relationships')
 if (work/'STATE.json').exists() and read(work/'STATE.json')!=identity:raise ValueError('STATE_IDENTITY_CHANGED_USE_LG06_FRESH_STATE')
 write(work/'STATE.json',identity);write(work/'QUESTIONS_USED.json',questions);write(work/'SOURCE_REGISTRY.json',read(ROOT/'SOURCE_REGISTRY.json'));write(work/'DATA_PIN.json',read(ROOT/'DATA_PIN.json'))
 rows=[];rag=None;model=None;emb=None;beat=None;started=time.monotonic();summary=dict(status='STARTING',phase='PREFLIGHT',format='RAGDONGY_LG06_TEXT',configured_questions_per_mode=len(questions),modes=['naive'],kg_used=False,native_kg_extraction_run=False,recorded=0,complete=False,clinical_pass_count=None,quality_acceptance=False,real_model_inference=False)
 try:
  write(work/'SUMMARY.json',summary);pack(work)
  model=Model(work);write(work/'MODEL_AUDIT.json',model.audit);emb=Embeddings(work,use_prepared=False)
  summary['synthetic_backend_test_only']=bool(model.audit.get('synthetic_test_only',False));print('E5_LOAD: tải/kiểm trọng số embedding; không trích KG.',flush=True)
  emb.encoder=await asyncio.to_thread(E5.E5Encoder,work.parent/'lg06_e5_models')
  chunks=await asyncio.to_thread(make_chunks,pages,emb.encoder.tokenizer);chunk_identity=digest(chunks)
  write(work/'CHUNK_MANIFEST.json',[{k:v for k,v in c.items() if k!='content'} for c in chunks])
  lookup={compute_mdhash_id(sanitize_text_for_encoding(c['content']),prefix='chunk-'):c for c in chunks};page_lookup={p['file_path']:p for p in pages}
  if len(lookup)!=len(chunks):raise ValueError('NATIVE_CHUNK_COLLISION')
  async def model_callback(prompt,system_prompt=None,history_messages=None,**kwargs):return await model(prompt,system_prompt=system_prompt,history_messages=history_messages,**kwargs)
  async def embedding_callback(texts,context='document',**kwargs):return await emb(texts,context=context,**kwargs)
  if (work/'db').exists() and not (work/'INDEX_READY.json').exists():(work/'db').rename(work/('db_failed_'+str(time.time_ns())))
  rag=LightRAG(working_dir=str(work/'db'),workspace='text_'+digest(str(work))[:12],llm_model_func=model_callback,llm_model_name=M.MODEL,embedding_func=EmbeddingFunc(embedding_dim=384,max_token_size=512,model_name='pinned_multilingual_e5_small',supports_asymmetric=True,func=embedding_callback),addon_params={'language':'Vietnamese'},user_prompt_prefix='',**ENGINE_CONFIG)
  await rag.initialize_storages();beat=asyncio.create_task(heartbeat(work,summary,model,emb,started));summary.update(status='IMPORTING_TEXT',phase='INDEX',pages=len(pages),chunks=len(chunks));write(work/'SUMMARY.json',summary)
  if not (work/'INDEX_READY.json').exists():
   # Official importer, chunks field only. Supplying no entities/relationships
   # never calls entity extraction, relationship extraction, or the LLM.
   await rag.ainsert_custom_kg(dict(chunks=[{k:c[k] for k in ['content','source_id','file_path','chunk_order_index']} for c in chunks],entities=[],relationships=[]))
   if model.calls:raise ValueError('UNEXPECTED_LLM_CALL_DURING_TEXT_IMPORT')
   write(work/'INDEX_READY.json',dict(tool=tool,chunks_sha256=chunk_identity,pages=len(pages),chunks=len(chunks),entities=0,relationships=0))
  elif read(work/'INDEX_READY.json')!=dict(tool=tool,chunks_sha256=chunk_identity,pages=len(pages),chunks=len(chunks),entities=0,relationships=0):raise ValueError('INDEX_IDENTITY_CHANGED')
  # Verify both stores before any query, including resumed workspaces.
  stored=await rag.text_chunks.get_by_ids(list(lookup))
  vectors=await rag.chunks_vdb.get_by_ids(list(lookup))
  if len(stored)!=len(lookup) or any(s is None for s in stored) or len(vectors)!=len(lookup):raise ValueError('TEXT_INDEX_INCOMPLETE_OR_DB_MISSING')
  for expected,s in zip(lookup.values(),stored):
   if s['content']!=sanitize_text_for_encoding(expected['content']) or s['file_path']!=expected['file_path']:raise ValueError('INDEX_SOURCE_CHANGED')
  if await rag.chunk_entity_relation_graph.get_all_nodes() or await rag.chunk_entity_relation_graph.get_all_edges():raise ValueError('GRAPH_MUST_BE_EMPTY')
  summary.update(graph_nodes=0,graph_edges=0,status='QUERYING',phase='QUERY');model.phase='QUERY'
  for q in questions:
   path=work/'cases'/(q['case_key']+'.json');binding=digest(dict(identity=identity,case=q))
   if path.exists() and getattr(args,'retry_errors',False) and read(path)['row']['status']=='CASE_ERROR':
    archive=work/'failed_attempts'/(str(time.time_ns())+'_'+path.name);archive.parent.mkdir(parents=True,exist_ok=True);path.replace(archive)
   if path.exists():
    rec=read(path);check=dict(rec);sha=check.pop('record_sha256')
    if digest(check)!=sha or rec['binding']!=binding:raise ValueError('CASE_CACHE_CHANGED')
    row=rec['row']
   else:
    try:
     result=await rag.aquery_llm(q['question'],param=QueryParam(user_prompt=USER_PROMPT,**QUERY_CONFIG))
     if model.integrity_error:raise ValueError(model.integrity_error)
     if result.get('data',{}).get('entities') or result.get('data',{}).get('relationships'):raise ValueError('KG_CONTEXT_FORBIDDEN')
     answer,generated=native_response(result);sources=[]
     for rc in result.get('data',{}).get('chunks',[]):
      c=lookup.get(rc['chunk_id'])
      if c is None or rc['content']!=sanitize_text_for_encoding(c['content']) or rc['file_path']!=c['file_path']:raise ValueError('RETRIEVED_SOURCE_CHANGED')
      sources.append(dict(reference_id=rc['reference_id'],chunk_id=rc['chunk_id'],**{k:v for k,v in c.items() if k!='content'}))
      p=page_lookup[c['file_path']];write(work/'retrieved_pages'/(p['file_path']+'.json'),p)
     row=dict(q,mode='naive',answer=answer,result=result,retrieved_sources=sources,status='GENERATED_PENDING_REVIEW' if generated else 'NO_CONTEXT_RESPONSE',llm_generated=generated,technical_checks=technical_checks(result,answer),clinical_acceptance=False)
    except Exception as e:
     if model.integrity_error or any(t in str(e) for t in ['CHANGED','DIFFERS','INVALID_EMBEDDING','KG_CONTEXT']):raise
     row=dict(q,mode='naive',answer='',result=dict(status='case_error',error=str(e)),status='CASE_ERROR',llm_generated=False,clinical_acceptance=False)
    rec=dict(binding=binding,row=row);rec['record_sha256']=digest(rec);write(path,rec)
   rows.append(row);summary['recorded']=len(rows);write(work/'ANSWER_RESULTS.json',rows);ev=evaluate(work,rows,questions);summary['correct_mcq_choice_so_far']=ev['correct_choice'];write(work/'SUMMARY.json',summary);review(work,rows,ev);pack(work);print('CASE',len(rows),'/',len(questions),q['case_key'],row['status'],'MCQ đúng',ev['correct_choice'],'/',ev['scored'],flush=True)
  bad=sum(r['status']=='CASE_ERROR' for r in rows);summary.update(status='ALL_CASES_RECORDED_PENDING_REVIEW' if not bad else 'RECORDED_WITH_CASE_ERRORS',phase='FINISHED',complete=len(rows)==len(questions) and not bad,api_or_empty_errors=bad,answer_status_counts=dict(collections.Counter(r['status'] for r in rows)),native_generated_answers=sum(r['llm_generated'] for r in rows))
 except (Exception,KeyboardInterrupt) as e:
  summary.update(status='FAILED_OR_INTERRUPTED',error=str(e));write(work/'ERROR.json',dict(error=str(e),traceback=traceback.format_exc()));raise
 finally:
  if beat:beat.cancel();await beat
  if rag:
   try:await rag.finalize_storages()
   except Exception as e:summary['storage_finalize_error']=str(e)
  summary.update(elapsed_seconds=time.monotonic()-started,recorded=len(rows),new_model_calls=model.calls if model else 0,new_model_responses=model.completed if model else 0,embedding_new=emb.new if emb else 0,embedding_cached=emb.cached if emb else 0,embedding_truncated=emb.truncated if emb else 0,actual_new_model_inference_this_attempt=bool(model and model.completed and not model.audit.get('synthetic_test_only',False)),real_model_inference=bool(list((work/'calls').rglob('RECEIPT.json'))) and bool(model and not model.audit.get('synthetic_test_only',False)))
  write(work/'SUMMARY.json',summary);write(work/'ANSWER_RESULTS.json',rows);ev=evaluate(work,rows,questions);review(work,rows,ev);pack(work);fcntl.flock(lockfile,fcntl.LOCK_UN);lockfile.close()

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--work-root',required=True);p.add_argument('--questions');p.add_argument('--retry-errors',action='store_true');args=p.parse_args()
 try:asyncio.run(run(args))
 except BaseException as e:
  work=Path(args.work_root).resolve();work.mkdir(parents=True,exist_ok=True);write(work/'LATEST_ATTEMPT_ERROR.json',dict(error=str(e),traceback=traceback.format_exc()));pack(work);raise
