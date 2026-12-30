"""Install pinned dependencies inside the user's activated virtualenv."""
from pathlib import Path
import subprocess,sys,json,importlib.metadata as md
ROOT=Path(__file__).resolve().parents[1];lock=json.loads((ROOT/'config/runtime.lock.json').read_text());tool=ROOT/'private/runtime'/lock['tool_name']
if sys.prefix==sys.base_prefix:raise SystemExit('Hãy kích hoạt .venv trước khi cài.')
if not (tool/'TOOL_MANIFEST.json').exists():raise SystemExit('Chạy bootstrap.py trước.')
try:torch_version=md.version('torch')
except md.PackageNotFoundError:raise SystemExit('Cài PyTorch phù hợp GPU/CUDA của máy theo hướng dẫn chính thức trước; script không tự chọn CUDA.')
constraint=ROOT/'var/install_constraints.txt';constraint.parent.mkdir(exist_ok=True);constraint.write_text('torch=='+torch_version+'\n')
subprocess.run([sys.executable,'-m','pip','install','-c',str(constraint),'-r',str(tool/'requirements_core.txt'),'-r',str(tool/'requirements_embedding.txt'),str(tool/'upstream'),'gradio==6.15.0','socksio==1.0.0'],check=True)
subprocess.run([sys.executable,'-m','pip','install','--no-deps','-e',str(ROOT)],check=True)
print('INSTALL_OK')
