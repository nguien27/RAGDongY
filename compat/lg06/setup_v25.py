"""Kaggle setup for one explicitly pinned backend per session."""
from pathlib import Path
import json,os,shutil,subprocess,sys,time,urllib.request
import model_backend as M
def command(args,work,env=None):
    with (work/'V25_SETUP.log').open('a') as log:
        child=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1,env=env)
        try:
            for line in child.stdout:print(line.rstrip(),flush=True);log.write(line);log.flush()
            code=child.wait()
            if code:raise subprocess.CalledProcessError(code,args)
        finally:
            if child.stdout:child.stdout.close()
            if child.poll() is None:child.terminate();child.wait()
def setup(work):
    work=Path(work);work.mkdir(parents=True,exist_ok=True)
    if not shutil.which('nvidia-smi'):raise RuntimeError('Bật GPU Kaggle rồi chạy lại; chưa tải model.')
    command(['nvidia-smi','--query-gpu=name,memory.total','--format=csv'],work)
    memory=subprocess.run(['nvidia-smi','--query-gpu=memory.total','--format=csv,noheader,nounits'],check=True,capture_output=True,text=True)
    if max(float(n.strip()) for n in memory.stdout.splitlines() if n.strip())<14000:raise RuntimeError('V25 cần GPU khoảng15GB trở lên; không tự giảm model/context.')
    client=M.Reviewer();version=None
    try:version=client.api('/api/version',timeout=5)['version']
    except (OSError,ValueError,KeyError):pass
    if version is not None and version!=M.OLLAMA_VERSION:raise ValueError('V25_OLLAMA_RUNNING_VERSION_CHANGED_USE_NEW_SESSION')
    env=dict(os.environ,OLLAMA_HOST='127.0.0.1:11434',OLLAMA_MODELS=str(work/'gd075_v25_llm_models'),OLLAMA_NUM_PARALLEL='1',OLLAMA_MAX_LOADED_MODELS='1',OLLAMA_CONTEXT_LENGTH=str(M.OPTIONS['num_ctx']))
    if version is None:
        binary=shutil.which('ollama');binary_version=''
        if binary:
            p=subprocess.run([binary,'--version'],capture_output=True,text=True);binary_version=p.stdout+p.stderr
        if not binary or M.OLLAMA_VERSION not in binary_version:
            if not shutil.which('zstd'):command(['apt-get','update'],work);command(['apt-get','install','-y','zstd'],work)
            installer=work/'install_v25_ollama.sh';urllib.request.urlretrieve('https://ollama.com/install.sh',installer)
            command(['sh',str(installer)],work,dict(env,OLLAMA_VERSION=M.OLLAMA_VERSION));binary=shutil.which('ollama')
        if not binary:raise RuntimeError('V25_OLLAMA_INSTALL_FAILED')
        with (work/'V25_OLLAMA_SERVER.log').open('a') as log:server=subprocess.Popen([binary,'serve'],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        start=time.monotonic()
        while time.monotonic()-start<60:
            if server.poll() is not None:raise RuntimeError('V25_OLLAMA_SERVER_EXITED')
            try:
                if client.api('/api/version',timeout=2)['version']!=M.OLLAMA_VERSION:raise ValueError('V25_OLLAMA_STARTED_WRONG_VERSION')
                break
            except OSError:time.sleep(.5)
        else:raise RuntimeError('V25_OLLAMA_START_TIMEOUT')
    tags=[t for t in client.api('/api/tags').get('models',[]) if M.MODEL in [t.get('model'),t.get('name')]]
    if not tags:
        minimum=10_300_000_000 if M.VARIANT=='QWEN' else 9_200_000_000
        if shutil.disk_usage(work).free<minimum:raise RuntimeError('V25_NOT_ENOUGH_SPACE_USE_FRESH_SESSION')
        req=urllib.request.Request(client.endpoint+'/api/pull',data=json.dumps({'model':M.MODEL,'stream':True}).encode(),headers={'Content-Type':'application/json'})
        with (work/'V25_SETUP.log').open('a') as log,urllib.request.urlopen(req,timeout=120) as response:
            last=0
            for line in response:
                p=json.loads(line);log.write(json.dumps(p)+'\n');log.flush()
                if p.get('error'):raise RuntimeError(p['error'])
                if time.monotonic()-last>5 or p.get('status')=='success':print('MODEL_DOWNLOAD',M.MODEL,p.get('status'),p.get('completed'),p.get('total'),flush=True);last=time.monotonic()
    for loaded in client.api('/api/ps').get('models',[]):
        name=loaded.get('name') or loaded.get('model')
        if name and name!=M.MODEL:client.api('/api/generate',{'model':name,'keep_alive':0,'stream':False},timeout=90)
    audit=client.identity();(work/'V25_SETUP_MODEL_IDENTITY.json').write_text(json.dumps(audit,indent=2)+'\n')
    print('MODEL_SETUP_OK',M.VARIANT,M.MODEL,M.MODEL_DIGEST,'— full GPU checked before inference.',flush=True)
if __name__=='__main__':setup(Path(sys.argv[1]))
