"""Run the B study from a clean Python process, using only local inputs."""
import sys
import subprocess
from member_b.common import ROOT

def run(*args):
    print(">>",*args,flush=True)
    subprocess.run([sys.executable,"-B","-X","utf8","-u","-m",*args],cwd=ROOT,check=True)

if __name__=="__main__":
    flags=set(sys.argv[1:])
    if flags-{"--rerun-a","--compare"}:
        raise SystemExit("python -B reproduce.py [--rerun-a] [--compare]")
    run("member_b.audit")
    run("pytest","-q")
    run("member_b.run",*(["--rerun-a"] if "--rerun-a" in flags else []))
    run("member_b.analysis")
    run("member_b.sensitivity")
    run("member_b.figures")
    run("member_b.evidence")
    run("member_b.context_check")
    run("member_b.verify",*(["--compare"] if "--compare" in flags else []))
    print("已完成模拟与读回验证。详见 build/outputs 和 build/figures。")
