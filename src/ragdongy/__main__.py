from pathlib import Path
import argparse,json,secrets
from .bridge import Bridge
from .ui import create_ui
from .fix1_runtime import verify_and_import

def main():
    p=argparse.ArgumentParser(description='RAGDongY GD09 FIX1 · Gradio chat')
    p.add_argument('--config',default='config/local.json')
    p.add_argument('--share',action='store_true',help='Public Gradio tunnel; login remains required')
    a=p.parse_args()
    config_path=Path(a.config).resolve();root=config_path.parent.parent
    cfg=json.loads(config_path.read_text())
    tool=(root/cfg['runtime']).resolve();work=(root/cfg['work']).resolve()
    if not (tool/'TOOL_MANIFEST.json').is_file():
        raise SystemExit('Thiếu runtime. Chạy python scripts/bootstrap.py trước.')
    Service=verify_and_import(root)
    bridge=Bridge(Service(tool,work));app=None
    try:
        bridge.start();app=create_ui(bridge);password=secrets.token_urlsafe(15)
        print('RAGDONGY_GD09_FIX1_UI_READY',flush=True)
        print('Đăng nhập: ragdongy | Mật khẩu: '+password,flush=True)
        app.queue(default_concurrency_limit=1,max_size=8).launch(
            server_name='127.0.0.1',server_port=int(cfg.get('port',7860)),share=a.share,
            auth=('ragdongy',password),css=app.gd08_css,theme='base',show_error=False,
            allowed_paths=[str(work/'RAGDONGY_LG06_WEB_RESULT.zip'),str(work/'exports')],max_threads=4)
    finally:
        if app:app.close()
        bridge.close()
if __name__=='__main__':main()
