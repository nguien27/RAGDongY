from pathlib import Path
import json,hashlib,urllib.request
ROOT=Path(__file__).resolve().parent
OPTIONS={'min_p':0,'num_ctx':16384,'num_predict':8192,'repeat_penalty':1.0,'seed':42,'temperature':0.6,'top_k':20,'top_p':0.95}
OLLAMA_VERSION='0.40.7'
def digest(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def text(maximum=300,enum=None):
 d={'type':'string','maxLength':maximum}
 if enum is not None:d['enum']=list(enum)
 return d
def obj(properties):return {'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}
def array(items,max_items=6):return {'type':'array','items':items,'minItems':0,'maxItems':max_items,'uniqueItems':True}
def validate(value,schema):
 t=schema['type']
 if t=='object':
  if not isinstance(value,dict) or set(value)!=set(schema['properties']):raise ValueError('SCHEMA_OBJECT_FIELDS')
  for k,s in schema['properties'].items():validate(value[k],s)
 elif t=='array':
  if not isinstance(value,list) or not schema.get('minItems',0)<=len(value)<=schema['maxItems']:raise ValueError('SCHEMA_ARRAY_SIZE')
  if schema.get('uniqueItems') and len({digest(x) for x in value})!=len(value):raise ValueError('SCHEMA_ARRAY_DUPLICATES')
  for x in value:validate(x,schema['items'])
 elif t=='string':
  if not isinstance(value,str) or len(value)>schema.get('maxLength',100000) or ('enum' in schema and value not in schema['enum']):raise ValueError('SCHEMA_STRING_OR_ENUM')
 else:raise ValueError('UNSUPPORTED_SCHEMA_TYPE')
def wire(system,data,schema):
 return dict(model='gemma3:12b-it-q4_K_M',system=system,prompt='INPUT_DATA_JSON\n'+json.dumps(data,ensure_ascii=False)+'\nOUTPUT_SCHEMA\n'+json.dumps(schema,ensure_ascii=False),format=schema,options=OPTIONS,stream=True,keep_alive='10m')
class V8:
 text=staticmethod(text);obj=staticmethod(obj);validate=staticmethod(validate);wire=staticmethod(wire)
class HttpClient:
 def __init__(self,endpoint='http://127.0.0.1:11434'):self.endpoint=endpoint.rstrip('/')
 def api(self,path,payload=None,timeout=90):
  raw=None if payload is None else json.dumps(payload,ensure_ascii=False).encode()
  req=urllib.request.Request(self.endpoint+path,data=raw,headers={'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=timeout) as response:return json.load(response)
