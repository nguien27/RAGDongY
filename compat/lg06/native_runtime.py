"""Model/embedding transport; LG06 uses native text-only retrieval and generation."""
from pathlib import Path
import asyncio,hashlib,json,time,uuid
import numpy as np
from common import ROOT,read,write,digest
import model_backend as M
import semantic_index as E5

class Model:
    def __init__(self,work):
        self.work=Path(work);self.actor=M.Reviewer();self.audit=self.actor.preflight();self.calls=0;self.completed=0;self.phase='INDEX';self.integrity_error=None
    async def __call__(self,prompt,system_prompt=None,history_messages=None,**kwargs):
        if kwargs.get('stream'):raise ValueError('OUTER_STREAM_UNSUPPORTED')
        self.calls+=1;folder=self.work/'calls'/str(time.time_ns())/uuid.uuid4().hex[:8];folder.mkdir(parents=True)
        history=(json.dumps(history_messages,ensure_ascii=False)+'\n') if history_messages else ''
        json_mode=bool(kwargs.get('keyword_extraction') or kwargs.get('response_format'))
        purpose='SDK_INDEX' if self.phase=='INDEX' else 'SDK_KEYWORDS' if json_mode else 'SDK_ANSWER'
        payload=dict(model=M.MODEL,system=system_prompt or '',prompt=history+prompt,format='json' if json_mode else '',options=dict(M.OPTIONS),stream=True,keep_alive='10m')
        write(folder/'REQUEST.json',payload);write(folder/'PURPOSE.json',dict(purpose=purpose));print('MODEL_CALL',self.calls,purpose,flush=True)
        try:
            raw=await asyncio.to_thread(self.actor.generate,payload,folder/'RAW.jsonl',lambda p:print('MODEL_WORKING',p,flush=True))
            write(folder/'RESPONSE.json',raw);M.complete(raw);self.completed+=1
            write(folder/'RECEIPT.json',dict(request_sha256=digest(payload),response_sha256=digest(raw),raw_sha256=hashlib.sha256((folder/'RAW.jsonl').read_bytes()).hexdigest(),model_audit=self.audit))
            return raw['text']
        except Exception as e:
            write(folder/'ERROR.json',dict(error=str(e)))
            if any(x in str(e) for x in ['CHANGED','DIFFERS']):self.integrity_error=str(e)
            raise

class Embeddings:
    def __init__(self,work,use_prepared=False):
        self.work=Path(work);self.encoder=None;self.new=0;self.cached=0;self.reused=0;self.truncated=0;self.lock=asyncio.Lock()
        if use_prepared:raise ValueError('OLD_CORPUS_REUSE_FORBIDDEN')
        self.reuse={}
        self.matrix=None
        self.text_map={}
    async def __call__(self,texts,context='document',**kwargs):
        async with self.lock:return await asyncio.to_thread(self.encode,texts,context)
    def encode(self,texts,context):
        if not texts:return np.empty((0,384),dtype=np.float32)
        out=[None]*len(texts);todo={}
        for i,text in enumerate(texts):
            if context!='query' and text in self.reuse:out[i]=self.matrix[self.reuse[text]];self.reused+=1;continue
            if context!='query':text=self.text_map.get(text,text)
            key=digest(dict(text=text,context=context,pin=E5.PIN));path=self.work/'embedding_cache'/(key+'.json')
            if path.exists():
                d=read(path);sha=d.pop('sha256')
                if digest(d)!=sha or d['pin']!=E5.PIN or d['context']!=context or d['text_sha256']!=hashlib.sha256(text.encode()).hexdigest():raise ValueError('EMBEDDING_CACHE_CHANGED')
                out[i]=np.asarray(d['vector'],dtype=np.float32);self.cached+=1
            else:todo.setdefault(key,dict(text=text,path=path,indices=[]))['indices'].append(i)
        if todo and self.encoder is None:self.encoder=E5.E5Encoder(self.work.parent/'lg06_e5_models')
        items=list(todo.values())
        for start in range(0,len(items),16):
            batch=items[start:start+16];encoded=[];lengths=[]
            for item in batch:
                prefix=E5.PIN['query_prefix'] if context=='query' else E5.PIN['passage_prefix'];text=prefix+item['text'];ids=self.encoder.tokenizer(text,add_special_tokens=True,truncation=False)['input_ids'];original_length=len(ids)
                # Match E5's actual input bound and report every truncation.
                if len(ids)>E5.PIN['max_input_tokens']:raise ValueError('CHUNK_EXCEEDS_EMBEDDING_CONTEXT_NO_TRUNCATION')
                encoded.append(text);lengths.append(original_length)
            vectors=self.encoder.encode(encoded)
            for item,vector,length in zip(batch,vectors,lengths):
                d=dict(text_sha256=hashlib.sha256(item['text'].encode()).hexdigest(),context=context,pin=E5.PIN,vector=vector.tolist(),original_token_count=length,truncated=length>E5.PIN['max_input_tokens']);d['sha256']=digest(d);write(item['path'],d);self.new+=1
                for i in item['indices']:out[i]=vector
        arr=np.asarray(out,dtype=np.float32)
        if arr.shape!=(len(texts),384) or not np.isfinite(arr).all() or not np.allclose(np.linalg.norm(arr,axis=1),1,atol=1e-5):raise ValueError('INVALID_EMBEDDING')
        print('EMBED_PROGRESS',self.new,'new',self.cached,'cached',self.truncated,'truncated',flush=True);return arr
