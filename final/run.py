"""Entrypoint. Default is offline verification of the committed outputs."""
from pathlib import Path
import argparse,os,subprocess,sys
ROOT=Path(__file__).resolve().parent
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('task',nargs='?',choices=['check','rebuild','full','report'],default='check')
    task=ap.parse_args().task
    def step(command):
        print('\n>>>',command,flush=True)
        subprocess.run([sys.executable,'-B','-X','utf8',*command.split()],cwd=ROOT,check=True,
                       env={**os.environ,'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OMP_NUM_THREADS':'1'})
    if task=='full':step('ac73.py')
    if task in ['full','rebuild']:
        for c in ['validate.py','decision.py','search.py','practical.py','evaluate.py','paired.py','near.py','paired.py select']:
            step(c)
        if task=='full':
            for c in ['evaluate.py ac','evaluate.py ac pilot','paired.py ac','challenge.py']:step(c)
        for c in ['uncertainty.py','water_salt.py','finance.py','operating.py','summary_tables.py']:step(c)
    step('verify.py')
    if task!='check':
        step('plots.py');step('write.py')
if __name__=='__main__':main()
