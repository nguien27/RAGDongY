"""RAGDongY interactive UI; uses the immutable LG06 tool package."""
from pathlib import Path
import argparse,asyncio,concurrent.futures,fcntl,hashlib,html,json,os,re,secrets,shutil,sys,threading,time,traceback,zipfile
os.environ.setdefault('LIGHTRAG_ADMIN_WRITE_MAX_HOLD_SECONDS','7200')
os.environ.setdefault('GRADIO_ANALYTICS_ENABLED','False')
os.environ['NO_PROXY']=','.join(filter(None,[os.environ.get('NO_PROXY',''),'127.0.0.1','localhost']))
PROMPT='Trả lời bằng tiếng Việt tự nhiên, trực tiếp vào câu hỏi. Chỉ sử dụng thông tin được các đoạn tài liệu truy xuất hỗ trợ; thiếu dữ kiện thì nói rõ giới hạn, không tự bổ sung từ kiến thức bên ngoài. Phân biệt bệnh, chứng và thể bệnh. Giữ đúng tên bài thuốc, vị thuốc và kỹ thuật; không trộn mô tả của hai bài thuốc hoặc hai thể bệnh. Dẫn nguồn [số] ngay sau nhận định. Không tự chẩn đoán, kê đơn cá nhân hay suy liều dùng từ ít triệu chứng. Với câu hỏi kiến thức, giải thích rõ ràng, không ép chọn A–E. Khoảng 150–300 từ khi cần; câu đơn giản có thể ngắn hơn.'
QUERY=dict(mode='naive',stream=False,top_k=32,chunk_top_k=20,max_total_tokens=8000,enable_rerank=False,include_references=True,response_type='Câu trả lời tiếng Việt tự nhiên, trực tiếp, có trích dẫn')

def source_panel(chunks):
 parts=['<p>Đây là các đoạn thực tế được truy xuất. Số trang là mốc trích trong bộ dữ liệu.</p>']
 for c in chunks:
  label=c['content'].splitlines()[0] if c['content'].startswith('[Tài liệu:') else c['file_path']
  title=html.escape(label.strip('[]'));rid=html.escape(str(c['reference_id']));content=html.escape(c['content'])
  parts.append('<details><summary>['+rid+'] '+title+'</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.6">'+content+'</pre></details>')
 return ''.join(parts) if chunks else '<p>Chưa tìm được đoạn tài liệu phù hợp.</p>'

class Service:
 def __init__(self,tool,work,benchmark=None):
  sys.path.insert(0,str(Path(tool).resolve()))
  import RUN_TEXT as R
  self.R=R;self.root=R.ROOT;self.work=Path(work).resolve();self.work.mkdir(parents=True,exist_ok=True);self.benchmark=Path(benchmark).resolve() if benchmark else None;self.rag=None;self.locks=[];self.mutex=asyncio.Lock();self.export_lock=threading.RLock();self.started=False
 def lock(self,path):
  f=path.open('a')
  try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:f.close();raise RuntimeError('WORKER_ĐANG_CHẠY: dừng worker hoặc web cũ trước khi mở web mới.')
  self.locks.append(f)
 async def start(self):
  R=self.R
  from lightrag import LightRAG
  from lightrag.utils import EmbeddingFunc,compute_mdhash_id,sanitize_text_for_encoding
  from text_corpus import load_pages,make_chunks
  tool_id=R.verify();self.lock(self.work/'WEB.lock');pages=load_pages()
  if self.benchmark and (self.benchmark/'db').is_dir() and (self.benchmark/'INDEX_READY.json').is_file():self.lock(self.benchmark/'RUN.lock')
  print('WEB: kiểm tra model Gemma12B và embedding E5...',flush=True)
  self.model=R.Model(self.work);self.model.phase='QUERY';self.emb=R.Embeddings(self.work,use_prepared=False);self.emb.encoder=await asyncio.to_thread(R.E5.E5Encoder,self.work.parent/'lg06_e5_models')
  self.chunks=await asyncio.to_thread(make_chunks,pages,self.emb.encoder.tokenizer)
  self.lookup={compute_mdhash_id(sanitize_text_for_encoding(c['content']),prefix='chunk-'):c for c in self.chunks};self.pages={p['file_path']:p for p in pages};reuse=False
  if self.benchmark and (self.benchmark/'db').is_dir() and (self.benchmark/'INDEX_READY.json').is_file():
   state=R.read(self.benchmark/'STATE.json');ready=R.read(self.benchmark/'INDEX_READY.json')
   if state['tool']!=tool_id or state['corpus_sha256']!=R.file_hash(self.root/'CORPUS_PAGES.json') or state['model_digest']!=R.M.MODEL_DIGEST or state['e5_pin']!=R.E5.PIN or ready['chunks_sha256']!=R.digest(self.chunks):raise ValueError('BENCHMARK_INDEX_IDENTITY_CHANGED')
   db=self.benchmark/'db';workspace='text_'+R.digest(str(self.benchmark))[:12];reuse=True
  else:
   db=self.work/'db';workspace='web_'+R.digest(str(self.work))[:12]
  identity=dict(format='RAGDONGY_LG06_WEB',tool=tool_id,server_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),corpus_sha256=R.file_hash(self.root/'CORPUS_PAGES.json'),model=R.M.MODEL,model_digest=R.M.MODEL_DIGEST,model_options=R.M.OPTIONS,e5_pin=R.E5.PIN,prompt=PROMPT,query=QUERY,existing_index_reused=reuse,db=str(db),workspace=workspace)
  if (self.work/'WEB_STATE.json').exists() and R.read(self.work/'WEB_STATE.json')!=identity:raise ValueError('WEB_STATE_CHANGED_USE_FRESH_WEB_FOLDER')
  R.write(self.work/'WEB_STATE.json',identity);R.write(self.work/'MODEL_AUDIT.json',self.model.audit)
  async def llm(prompt,system_prompt=None,history_messages=None,**kwargs):return await self.model(prompt,system_prompt=system_prompt,history_messages=history_messages,**kwargs)
  async def embed(texts,context='document',**kwargs):return await self.emb(texts,context=context,**kwargs)
  config=dict(R.ENGINE_CONFIG,enable_llm_cache=False)
  self.rag=LightRAG(working_dir=str(db),workspace=workspace,llm_model_func=llm,llm_model_name=R.M.MODEL,embedding_func=EmbeddingFunc(embedding_dim=384,max_token_size=512,model_name='pinned_multilingual_e5_small',supports_asymmetric=True,func=embed),addon_params={'language':'Vietnamese'},user_prompt_prefix='',**config)
  await self.rag.initialize_storages()
  if not reuse and not (self.work/'WEB_INDEX_READY.json').exists():
   print('WEB: lập chỉ mục text lần đầu, không tạo KG và không chạy bộ 20 câu.',flush=True)
   await self.rag.ainsert_custom_kg(dict(chunks=[{k:c[k] for k in ['content','source_id','file_path','chunk_order_index']} for c in self.chunks],entities=[],relationships=[]))
   if self.model.calls:raise ValueError('UNEXPECTED_LLM_INDEX_CALL')
   R.write(self.work/'WEB_INDEX_READY.json',dict(chunks_sha256=R.digest(self.chunks)))
  stored=await self.rag.text_chunks.get_by_ids(list(self.lookup));vec=await self.rag.chunks_vdb.get_by_ids(list(self.lookup))
  if len(stored)!=len(self.lookup) or len(vec)!=len(self.lookup) or any(s is None for s in stored):raise ValueError('TEXT_INDEX_INCOMPLETE')
  for c,s in zip(self.lookup.values(),stored):
   if s['content']!=sanitize_text_for_encoding(c['content']) or s['file_path']!=c['file_path']:raise ValueError('INDEX_SOURCE_CHANGED')
  if await self.rag.chunk_entity_relation_graph.get_all_nodes() or await self.rag.chunk_entity_relation_graph.get_all_edges():raise ValueError('KG_FORBIDDEN')
  self.started=True;self.export();print('WEB_READY: '+str(len(pages))+' trang, '+str(len(self.chunks))+' đoạn; '+('dùng lại chỉ mục LG06.' if reuse else 'chỉ mục web đã sẵn sàng.'),flush=True)
  return identity
 async def ask(self,question):
  question=question.strip()
  if not question:return '', '', 'Bạn hãy nhập câu hỏi.',str(self.export())
  if len(question)>1800 or len(self.emb.encoder.tokenizer('query: '+question,add_special_tokens=True,truncation=False)['input_ids'])>512:return '', '', 'Câu hỏi quá dài. Bạn hãy rút gọn hoặc tách thành vài câu hỏi.',str(self.export())
  async with self.mutex:
   from lightrag import QueryParam
   from lightrag.utils import sanitize_text_for_encoding
   R=self.R;request_id=str(time.time_ns());start=time.monotonic()
   try:
    result=await self.rag.aquery_llm(question,param=QueryParam(user_prompt=PROMPT,**QUERY))
    if self.model.integrity_error:raise ValueError(self.model.integrity_error)
    if result.get('data',{}).get('entities') or result.get('data',{}).get('relationships'):raise ValueError('KG_CONTEXT_FORBIDDEN')
    answer,generated=R.native_response(result);sources=result.get('data',{}).get('chunks',[])
    for c in sources:
     original=self.lookup.get(c['chunk_id'])
     if original is None or c['file_path']!=original['file_path'] or c['content']!=sanitize_text_for_encoding(original['content']):raise ValueError('RETRIEVED_SOURCE_CHANGED')
     p=self.pages[c['file_path']];R.write(self.work/'retrieved_pages'/(p['file_path']+'.json'),p)
    row=dict(request_id=request_id,question=question,answer=answer,result=result,elapsed_seconds=time.monotonic()-start,llm_generated=generated,mode='naive',kg_used=False,content_pass=None,model_audit=self.model.audit)
    R.write(self.work/'queries'/(request_id+'.json'),row)
    status=f"Đã truy xuất {len(sources)} đoạn · {row['elapsed_seconds']:.1f} giây · Chưa chấm chất lượng nội dung."
    return answer,source_panel(sources),status,str(self.export())
   except Exception as e:
    R.write(self.work/'errors'/(request_id+'.json'),dict(question=question,error=str(e),traceback=traceback.format_exc()))
    print('WEB_QUERY_ERROR',request_id,str(e),flush=True)
    return 'Chưa tạo được câu trả lời cho câu này.', '', 'Lỗi yêu cầu '+request_id+'. Tải ZIP phiên hỏi đáp để kiểm tra lỗi.',str(self.export())
 def export(self):
  with self.export_lock:
   target=self.work/'RAGDONGY_LG06_WEB_RESULT.zip';temp=target.with_suffix('.tmp')
   with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(self.work.rglob('*')):
     if p.is_file() and not any(x in {'db','embedding_cache'} for x in p.relative_to(self.work).parts) and p.suffix in {'.json','.jsonl','.txt','.log'}:z.write(p,p.relative_to(self.work))
   temp.replace(target);return target
 async def close(self):
  try:
   if self.rag:await self.rag.finalize_storages()
  finally:
   self.export()
   for f in self.locks:fcntl.flock(f,fcntl.LOCK_UN);f.close()
   self.locks=[]

class Bridge:
 def __init__(self,service):
  self.service=service;self.loop=asyncio.new_event_loop();self.thread=threading.Thread(target=self.loop.run_forever,daemon=True);self.thread.start()
 def start(self):return asyncio.run_coroutine_threadsafe(self.service.start(),self.loop).result()
 def ask(self,question):return asyncio.run_coroutine_threadsafe(self.service.ask(question),self.loop).result()
 def close(self):
  try:asyncio.run_coroutine_threadsafe(self.service.close(),self.loop).result(timeout=30)
  finally:self.loop.call_soon_threadsafe(self.loop.stop);self.thread.join(timeout=5)

