"""Run from anywhere. Outputs belong to this extension, never to the A or B source folders."""
from pathlib import Path
import argparse,os,sys,subprocess,time,shutil
ROOT=Path(__file__).resolve().parent
REF=ROOT/'reference' if (ROOT/'reference/member_a').exists() else ROOT.parent
STEPS={
'audit':['audit.py','adjoint.py','relax.py'],
'four':['grid.py','four.py','envelope.py'],
'calendar':['daily.py','improve.py','fixed.py','screen.py','refine_fixed.py','annual.py'],
'control':['policy.py freeze','policy.py test'],
'analyze':['experiments.py','verify.py','export_tables.py'],
'present':['figures.py','write_report.py']}
def cmd(args,wd=ROOT):
    print('>>',args,flush=True)
    start=time.perf_counter()
    subprocess.run([sys.executable,'-B','-X','utf8','-u',*args.split()],cwd=wd,check=True)
    print('seconds',round(time.perf_counter()-start,2),flush=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--step',choices=list(STEPS)+['parent','check','all'],default='all')
    a=p.parse_args()
    for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[k]='1'
    if a.step=='check':return cmd('quickcheck.py')
    if a.step in ['parent','all']:
        # Reference input hashes are checked before original scripts run in their build replica.
        cmd('reproduce.py --rerun-a --compare',REF)
    for k,steps in STEPS.items():
        if a.step in ['all',k]:
            for s in steps:cmd(s)
if __name__=='__main__':main()
