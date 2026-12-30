"""Source-bound text windows, with no LLM extraction and no assessment input."""
import hashlib
from common import read,write,digest,ROOT
POLICY=dict(version=1,body_tokens=384,overlap_tokens=64,max_embedding_tokens=512,source='CORPUS_PAGES.json',encoding='prevalidated deterministic conversion; raw text retained')
def load_pages(path=None):
 pages=read(path or ROOT/'CORPUS_PAGES.json');seen=set()
 for p in pages:
  if p['file_path'] in seen:raise ValueError('DUPLICATE_SOURCE_PAGE')
  seen.add(p['file_path'])
  for key in ['raw','normalized','clean']:
   if hashlib.sha256(p[key+'_text'].encode()).hexdigest()!=p[key+'_sha256']:raise ValueError('SOURCE_TEXT_CHANGED')
  if '\n'.join(p['normalized_text'][s['start']:s['end']] for s in p['retained_normalized_line_spans'])!=p['clean_text']:raise ValueError('SOURCE_SPANS_CHANGED')
 return pages

def make_chunks(pages,tokenizer):
 result=[]
 for p in pages:
  text=p['clean_text'];label=f"[Tài liệu: {p['title']} | trang trích {p['page']}]\n"
  prefix_tokens=len(tokenizer('passage: '+label,add_special_tokens=True,truncation=False)['input_ids'])
  budget=min(POLICY['body_tokens'],POLICY['max_embedding_tokens']-prefix_tokens-24)
  if budget<64:raise ValueError('SOURCE_TITLE_TOO_LONG')
  enc=tokenizer(text,add_special_tokens=False,truncation=False,return_offsets_mapping=True)
  offsets=enc['offset_mapping']
  if not offsets:raise ValueError('PAGE_HAS_NO_TOKENS')
  # Token positions are used only to locate original characters; never decode
  # and re-encode medication names, units or numerical values.
  start=0
  while start<len(offsets):
   end=min(len(offsets),start+budget);a=0 if start==0 else offsets[start][0];b=len(text) if end==len(offsets) else offsets[end-1][1]
   content=label+text[a:b]
   count=len(tokenizer('passage: '+content,add_special_tokens=True,truncation=False)['input_ids'])
   while count>POLICY['max_embedding_tokens'] and end>start+1:
    end-=8;b=offsets[end-1][1];content=label+text[a:b];count=len(tokenizer('passage: '+content,add_special_tokens=True,truncation=False)['input_ids'])
   if count>POLICY['max_embedding_tokens']:raise ValueError('CHUNK_EXCEEDS_EMBEDDING_CONTEXT')
   result.append(dict(content=content,source_id=p['source_id']+'__'+str(p['page'])+'__'+str(a),file_path=p['file_path'],chunk_order_index=len(result),source_book_id=p['source_id'],page=p['page'],clean_char_start=a,clean_char_end=b,clean_page_sha256=p['clean_sha256'],content_sha256=hashlib.sha256(content.encode()).hexdigest(),embedding_token_count=count))
   if end==len(offsets):break
   start=max(start+1,end-POLICY['overlap_tokens'])
 if len({r['content_sha256'] for r in result})!=len(result):raise ValueError('DUPLICATE_CHUNK_CONTENT')
 return result
