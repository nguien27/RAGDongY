"""Rebuild metrics/report after explicitly labeled semantic review; no model calls."""
from pathlib import Path
import argparse,shutil,json
import run_eval,metrics
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--work',required=True);p.add_argument('--manual');a=p.parse_args();w=Path(a.work).resolve()
 if a.manual and Path(a.manual).resolve()!=w/'MANUAL_REVIEW.json':shutil.copy2(a.manual,w/'MANUAL_REVIEW.json')
 state=metrics.read(w/'EVAL_STATE.json');q=run_eval.B/('QUESTIONS_ONLY50.json' if state['split']=='all' else 'QUESTIONS_'+state['split'].upper()+'.json')
 elapsed=metrics.read(w/'SUMMARY.json').get('elapsed_seconds_this_run',0) if (w/'SUMMARY.json').exists() else 0
 print(json.dumps(run_eval.report_now(w,q,elapsed),ensure_ascii=False,indent=2));run_eval.pack(w)
