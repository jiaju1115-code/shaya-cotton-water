from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "member_a"
BUILD = ROOT / "build"
REPLICA = BUILD / "replica"
DATA = BUILD / "data"
OUT = BUILD / "outputs"
FIG = BUILD / "figures"
CONFIG = ROOT / "configs/experiment.json"
CFG = json.loads(CONFIG.read_text(encoding="utf8"))
YEAR, BASE = CFG["reference_year"], CFG["baseline"]
LIMITS = CFG["yield_loss_limits_pct"]
STAGES = CFG["stage_names"]
Q = [f"q{k}_mm" for k in range(1,5)]
EPS = CFG["tolerance_mm"]
DAY = np.arange(100,269)
ST = np.searchsorted(168 * np.array(CFG["stage_fractions"]), DAY - 100, side="right")
SLICES = [np.flatnonzero(ST == j) for j in range(4)]
METRICS = ["yield_seed_t_ha","cwu_blue_m3_ha","cwu_green_m3_ha","wf_blue_m3_t",
           "wf_green_m3_t","wf_consumptive_m3_t"]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def save(df, dest, **kwargs):
    p = OUT / dest
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(p, index=False, na_rep="NA", encoding="utf-8-sig", lineterminator="\n", **kwargs)

def check(cond, message):
    if not np.all(cond):
        raise ValueError(message)

def read(name):
    return pd.read_csv(OUT / (name + ".csv"), encoding="utf-8-sig",float_precision="round_trip")
