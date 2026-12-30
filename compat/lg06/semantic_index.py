"""Pinned E5 encoder reused from LG05; no training or corpus-specific answers."""
from pathlib import Path
import hashlib,importlib.metadata,json,os,re,time
import numpy as np

ROOT=Path(__file__).resolve().parent
PIN=json.loads((ROOT/'E5_MODEL_PIN.json').read_text())
_engines={}

def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def write(path,v):
    path=Path(path);temp=path.with_name(path.name+'.tmp')
    temp.write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n');temp.replace(path)

def normalize(vectors,dimension=384):
    x=np.asarray(vectors,dtype=np.float32)
    if x.ndim!=2 or x.shape[1]!=dimension or not np.isfinite(x).all():raise ValueError('DENSE_INVALID_VECTOR_MATRIX')
    norm=np.linalg.norm(x,axis=1,keepdims=True)
    if np.any(norm<=0):raise ValueError('DENSE_ZERO_VECTOR')
    return (x/norm).astype(np.float32)

def mean_pool(hidden,attention_mask):
    x=np.asarray(hidden,dtype=np.float32);mask=np.asarray(attention_mask)
    if x.ndim!=3 or mask.shape!=x.shape[:2] or np.any(mask.sum(axis=1)==0):raise ValueError('DENSE_INVALID_ATTENTION_MASK')
    pooled=np.where(mask[...,None]>0,x,np.float32(0)).sum(axis=1)/mask.sum(axis=1,keepdims=True).astype(np.float32)
    return normalize(pooled,x.shape[-1])

def native_windows(rows,tokenizer,pin=PIN):
    result=[]
    for parent_index,parent in enumerate(rows):
        text=parent['exact_text'];prefix=pin['passage_prefix']+parent['source_chapter_title']+'\n'
        prefix_length=len(tokenizer(prefix,add_special_tokens=True,truncation=False)['input_ids'])
        budget=min(pin['window_body_tokens'],pin['max_input_tokens']-prefix_length-16)
        if budget<1:raise ValueError('DENSE_NATIVE_TITLE_EXCEEDS_CONTEXT')
        encoded=tokenizer(text,add_special_tokens=False,truncation=False,return_offsets_mapping=True,verbose=False)
        offsets=encoded['offset_mapping']
        if not offsets:raise ValueError('DENSE_PARENT_WITHOUT_NATIVE_TOKENS')
        if len(offsets)<=budget:ranges=[(0,len(text))]
        else:
            ranges=[]
            stride=min(pin['window_stride_tokens'],max(1,budget*2//3))
            for start in range(0,len(offsets),stride):
                end=min(len(offsets),start+budget)
                ranges.append((offsets[start][0],offsets[end-1][1]))
                if end==len(offsets):break
        for start,end in ranges:
            native=text[start:end];passage=prefix+native
            length=len(tokenizer(passage,add_special_tokens=True,truncation=False)['input_ids'])
            if length>pin['max_input_tokens']:raise ValueError('DENSE_WINDOW_EXCEEDS_CONTEXT_NO_TRUNCATION')
            result.append({'parent_index':parent_index,'source_id':parent['source_id'],
               'pdf_page_1_based':parent['pdf_page_1_based'],
               'source_focal_sha256':parent['source_focal_sha256'],
               'native_char_start':start,'native_char_end':end,
               'native_window_sha256':hashlib.sha256(native.encode()).hexdigest(),
               'encoded_text_sha256':hashlib.sha256(passage.encode()).hexdigest(),
               'encoded_token_count':length,'encoded_text':passage})
    return result

def verify_native_windows(rows,windows,pin=PIN):
    seen=set()
    for w in windows:
        i=w['parent_index'];a=w['native_char_start'];b=w['native_char_end']
        if type(i) is not int or not 0<=i<len(rows) or type(a) is not int or type(b) is not int:raise ValueError('DENSE_NATIVE_WINDOW_INDEX_INVALID')
        row=rows[i]
        if not 0<=a<b<=len(row['exact_text']):raise ValueError('DENSE_NATIVE_WINDOW_OFFSETS_INVALID')
        if any(w[k]!=row[k] for k in ['source_id','pdf_page_1_based','source_focal_sha256']):raise ValueError('DENSE_NATIVE_WINDOW_SOURCE_CHANGED')
        native=row['exact_text'][a:b];text=pin['passage_prefix']+row['source_chapter_title']+'\n'+native
        if hashlib.sha256(native.encode()).hexdigest()!=w['native_window_sha256'] or hashlib.sha256(text.encode()).hexdigest()!=w['encoded_text_sha256']:raise ValueError('DENSE_NATIVE_WINDOW_TEXT_CHANGED')
        if not 0<w['encoded_token_count']<=pin['max_input_tokens']:raise ValueError('DENSE_NATIVE_WINDOW_TOKEN_COUNT_INVALID')
        seen.add(i)
    if seen!=set(range(len(rows))):raise ValueError('DENSE_NATIVE_PARENT_NOT_INDEXED')

def parent_scores(vectors,parents,query,parent_count):
    x=np.asarray(vectors,dtype=np.float32);q=np.asarray(query,dtype=np.float32)
    if q.shape!=(x.shape[1],) or not np.isfinite(q).all():raise ValueError('DENSE_INVALID_QUERY_VECTOR')
    if len(parents)!=len(x) or any(type(i) is not int or i<0 or i>=parent_count for i in parents):raise ValueError('DENSE_INVALID_PARENT_MAPPING')
    scores=np.full(parent_count,-np.inf,dtype=np.float32)
    np.maximum.at(scores,np.asarray(parents,dtype=np.int64),x@q)
    if not np.isfinite(scores).all():raise ValueError('DENSE_PARENT_MISSING_WINDOW')
    return scores

class E5Encoder:
    def __init__(self,cache_root):
        # Optional heavy dependencies are never imported by QA/REFERENCE arms.
        os.environ.setdefault('USE_TF','0');os.environ.setdefault('USE_FLAX','0')
        os.environ.setdefault('HF_HUB_DISABLE_XET','1')
        import torch
        from transformers import AutoModel,AutoTokenizer
        from huggingface_hub import snapshot_download
        for name,version in PIN['runtime_versions'].items():
            if importlib.metadata.version(name)!=version:raise ValueError('DENSE_DEPENDENCY_VERSION_DIFFERS_'+name)
        self.versions={name:importlib.metadata.version(name) for name in PIN['runtime_versions']}
        self.versions.update(torch=torch.__version__,numpy=np.__version__)
        torch.set_num_threads(max(1,min(4,os.cpu_count() or 1)));torch.manual_seed(42)
        folder=Path(snapshot_download(PIN['repo_id'],revision=PIN['revision'],cache_dir=str(cache_root),
          allow_patterns=['config.json','model.safetensors','tokenizer.json','tokenizer_config.json','special_tokens_map.json','sentencepiece.bpe.model']))
        if folder.name!=PIN['revision']:raise ValueError('DENSE_MODEL_REVISION_DIFFERS')
        if file_hash(folder/PIN['weight_file'])!=PIN['weight_sha256']:raise ValueError('DENSE_WEIGHT_SHA_DIFFERS')
        self.file_hashes={p.name:file_hash(p) for p in sorted(folder.iterdir()) if p.is_file()}
        self.tokenizer=AutoTokenizer.from_pretrained(str(folder),use_fast=True,trust_remote_code=False,local_files_only=True)
        if not self.tokenizer.is_fast:raise ValueError('DENSE_REQUIRES_NATIVE_FAST_TOKEN_OFFSETS')
        self.model=AutoModel.from_pretrained(str(folder),use_safetensors=True,torch_dtype=torch.float32,
             trust_remote_code=False,local_files_only=True).to('cpu').eval()
        if self.model.config.hidden_size!=PIN['embedding_dim']:raise ValueError('DENSE_DIMENSION_DIFFERS')
        self.torch=torch

    def encode(self,texts):
        for text in texts:
            if len(self.tokenizer(text,truncation=False)['input_ids'])>PIN['max_input_tokens']:
                raise ValueError('DENSE_INPUT_EXCEEDS_CONTEXT_NO_TRUNCATION')
        batch=self.tokenizer(texts,padding=True,truncation=False,return_tensors='pt')
        with self.torch.inference_mode():output=self.model(**batch,return_dict=True)
        return mean_pool(output.last_hidden_state.cpu().numpy(),batch['attention_mask'].cpu().numpy())

