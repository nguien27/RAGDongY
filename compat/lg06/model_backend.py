"""Explicit model-specific transport; never relabel another model as Qwen."""
from pathlib import Path
import hashlib,json,os,re,time,urllib.request
import tcm_protocol as P
from tcm_protocol import HttpClient as HttpBase
ROOT=Path(__file__).resolve().parent
VARIANT=os.environ.get('GD075_V25_MODEL','GEMMA').upper()
if VARIANT!='GEMMA':raise ValueError('TCM_V36_REQUIRES_PINNED_GEMMA')
if VARIANT not in {'QWEN','GEMMA'}:raise ValueError('V25_UNKNOWN_MODEL_VARIANT')
PIN=json.loads((ROOT/'V25_MODEL_PINS.json').read_text())[VARIANT]
MODEL=PIN['model'];MODEL_DIGEST=PIN['digest'];OPTIONS=dict(P.OPTIONS)
OLLAMA_VERSION=P.OLLAMA_VERSION

def wire(system,data,schema):
    value=P.V8.wire(system,data,schema);value['model']=MODEL
    if not PIN['thinking']:value.pop('think',None)
    return value

def complete(raw):
    f=raw.get('final',{})
    if raw.get('model')!=MODEL or f.get('done') is not True or f.get('done_reason')!='stop' or type(f.get('eval_count')) is not int or f['eval_count']<=0:raise ValueError('V25_RESPONSE_INCOMPLETE_OR_WRONG_MODEL')
    if PIN['thinking'] and not raw.get('thinking','').strip():raise ValueError('V25_QWEN_THINKING_STREAM_MISSING')

class Reviewer(HttpBase):
    def identity(self):
        version=self.api('/api/version')['version']
        if version!=OLLAMA_VERSION:raise ValueError('V25_OLLAMA_VERSION_DIFFERS:'+version)
        tags=[t for t in self.api('/api/tags').get('models',[]) if MODEL in [t.get('name'),t.get('model')]]
        if len(tags)!=1 or tags[0].get('digest','').removeprefix('sha256:')!=MODEL_DIGEST:raise ValueError('V25_MODEL_FULL_DIGEST_DIFFERS')
        show=self.api('/api/show',{'model':MODEL});details=show.get('details',{});cap=show.get('capabilities',[])
        if details.get('family')!=PIN['family'] or details.get('quantization_level')!='Q4_K_M' or 'completion' not in cap or (PIN['thinking'] and 'thinking' not in cap):raise ValueError('V25_MODEL_FAMILY_QUANTIZATION_OR_CAPABILITIES_DIFFERS')
        return {'model':MODEL,'digest':MODEL_DIGEST,'predeclared_full_digest':MODEL_DIGEST,'model_pin':PIN,
          'ollama_version':version,'details':details,'show_sha256':P.digest(show),'model_size':tags[0].get('size'),
          'capabilities':cap,'options':OPTIONS,'thinking_required':PIN['thinking'],'synthetic_test_only':False}
    def preflight(self):
        self.audit=self.identity()
        r=self.api('/api/generate',{'model':MODEL,'keep_alive':'10m','stream':False,'options':{'num_ctx':OPTIONS['num_ctx'],'num_predict':0}},timeout=120)
        if r.get('done') is not True:raise ValueError('V25_MODEL_WARMUP_INCOMPLETE')
        self.gpu_snapshot=self.gpu();return self.audit
    def gpu(self):
        models=[m for m in self.api('/api/ps').get('models',[]) if MODEL in [m.get('name'),m.get('model')]]
        if len(models)!=1:raise ValueError('V25_MODEL_NOT_LOADED')
        m=models[0];size=m.get('size',0);vram=m.get('size_vram',0)
        if m.get('digest','').removeprefix('sha256:')!=MODEL_DIGEST or type(size) is not int or size<=0 or type(vram) is not int or vram<size:raise ValueError('V25_FULL_GPU_REQUIRED')
        if m.get('context_length',OPTIONS['num_ctx'])!=OPTIONS['num_ctx']:raise ValueError('V25_CONTEXT_CHANGED')
        return m
    def generate(self,payload,raw_path,progress):
        keys={'format','keep_alive','model','options','prompt','stream','system'}|({'think'} if PIN['thinking'] else set())
        if set(payload)!=keys or payload['model']!=MODEL or payload['options']!=OPTIONS or payload['stream'] is not True or (PIN['thinking'] and payload.get('think') is not True):raise ValueError('V25_REQUEST_MODEL_OR_OPTIONS_CHANGED')
        if self.identity()!=self.audit:raise ValueError('V25_MODEL_CHANGED_BEFORE_REQUEST')
        self.gpu();started=time.monotonic();last=started;text=[];thinking=[];final=None;count=0
        request=urllib.request.Request(self.endpoint+'/api/generate',data=json.dumps(payload,ensure_ascii=False).encode(),headers={'Content-Type':'application/json'})
        raw_path.parent.mkdir(parents=True,exist_ok=True)
        with raw_path.open('xb') as archive,urllib.request.urlopen(request,timeout=90) as response:
            for line in response:
                archive.write(line);archive.flush()
                if time.monotonic()-started>600:raise TimeoutError('V25_MODEL_TASK_LIMIT_600_SECONDS')
                if not line.strip():continue
                part=json.loads(line);count+=1
                if part.get('error'):raise RuntimeError('V25_OLLAMA_ERROR:'+part['error'])
                if part.get('model')!=MODEL or final is not None:raise ValueError('V25_STREAM_MODEL_CHANGED_OR_DATA_AFTER_FINAL')
                if not isinstance(part.get('response',''),str) or not isinstance(part.get('thinking',''),str):raise ValueError('V25_STREAM_TEXT_TYPE')
                text.append(part.get('response',''));thinking.append(part.get('thinking',''))
                if part.get('done') is True:final=part
                if time.monotonic()-last>=5:
                    progress({'seconds':round(time.monotonic()-started,1),'chunks':count,'answer_chars':sum(map(len,text)),'thinking_chars':sum(map(len,thinking))});last=time.monotonic()
        if self.identity()!=self.audit:raise ValueError('V25_MODEL_CHANGED_DURING_REQUEST')
        self.gpu()
        return {'model':MODEL,'text':''.join(text),'thinking':''.join(thinking),'final':final,'stream_chunks':count,'elapsed_seconds':time.monotonic()-started}
