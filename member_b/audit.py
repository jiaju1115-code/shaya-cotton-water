"""Check A's reference files. Run the original write-on-import scripts only in build/."""
import argparse
import json
import shutil
import subprocess
import sys

from .common import A, BUILD, ROOT, REPLICA, check, pd, save, sha


def check_inputs():
    locked = json.loads((ROOT / "checks/member_a_sha256.json").read_text(encoding="utf8"))
    for name, expected in locked.items():
        check(sha(A / name) == expected, "成员 A 的源码或参考输入与研究版本不符 " + name)
    print("成员 A 固定文件核对通过", len(locked))
    return locked


def audit(rerun=False, calibrate=False, legacy_docs=False):
    locked = check_inputs()
    if not (rerun or calibrate or legacy_docs):
        return
    for name in locked:
        target = REPLICA / name
        target.parent.mkdir(parents=True, exist_ok=True)
        # Only calibration.csv is an input to the historical document builder.
        # The simulation must create all other results itself.
        if not name.startswith("results/") or (legacy_docs and name == "results/calibration.csv" and not calibrate):
            shutil.copyfile(A / name, target)
    scripts = []
    products = []
    if rerun or legacy_docs:
        scripts.append("run_model.py")
        products.extend(["scenario_by_year", "scenario_summary", "base_years", "daily_2015_400_12"])
    if calibrate:
        scripts.append("calibrate.py")
        products.append("calibration")
    if legacy_docs:
        scripts.extend(["plots.py", "build_two_docs.py"])
    for name in scripts:
        subprocess.run([sys.executable, "-B", "-X", "utf8", str(REPLICA / name)],
                       cwd=REPLICA, check=True)
    rows = []
    for name in products:
        rel = "results/" + name + ".csv"
        expected, actual = pd.read_csv(A / rel), pd.read_csv(REPLICA / rel)
        pd.testing.assert_frame_equal(expected, actual, atol=1e-10, rtol=0)
        gap = (expected.select_dtypes("number") - actual.select_dtypes("number")).abs().max().max()
        rows.append([rel, len(expected), gap, sha(A / rel) == sha(REPLICA / rel)])
    report = pd.DataFrame(rows, columns=["file", "rows", "max_abs_diff", "byte_equal"])
    save(report, BUILD / "audit/A_reproduction.csv")
    print(report.to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rerun", action="store_true")
    parser.add_argument("--calibrate", action="store_true")
    parser.add_argument("--legacy-docs", action="store_true")
    options = parser.parse_args()
    audit(options.rerun, options.calibrate, options.legacy_docs)
