from pathlib import Path
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];lock=json.loads((ROOT/'config/runtime.lock.json').read_text());tool=ROOT/'private/runtime'/lock['tool_name'];work=ROOT/'var';work.mkdir(exist_ok=True)
# Original model installer checks NVIDIA VRAM and exact Ollama/model pins.
subprocess.run([sys.executable,str(tool/'setup_v25.py'),str(work)],cwd=tool,check=True)
