#!/usr/bin/env python3
"""Étape 2 : worker exécuté dans chaque conteneur.

--mode worker   : pioche les sous-problèmes dans /work/queue jusqu'à épuisement (ou fin du temps global)
--mode baseline : résout le problème complet (référence de comparaison)

Le "claim" d'un sous-problème se fait par os.rename (atomique) : deux conteneurs ne peuvent
jamais prendre le même fichier.
"""
import argparse
import fcntl
import json
import os
import re
import socket
import subprocess
import tempfile
import time
from pathlib import Path

WORK = Path(os.environ.get("WORK_DIR", "/work"))
QUEUE, CLAIMED, RESULTS, SHARED = (WORK / d for d in ("queue", "claimed", "results", "shared"))
MODEL = os.environ.get("MODEL", str(WORK / "model" / "horaire.mzn"))
DATA = os.environ.get("DATA", str(WORK / "model" / "bench_A.dzn"))
SOLVER = os.environ.get("SOLVER", "cp-sat")
CORES = int(os.environ.get("CORES", "2"))
TIME_LIMIT_S = float(os.environ.get("TIME_LIMIT_S", "300"))    # temps global (identique baseline / parallèle)
SUB_LIMIT_S = float(os.environ.get("SUB_LIMIT_S", "60"))       # plafond par sous-problème
START_EPOCH = float(os.environ.get("START_EPOCH") or 0) or time.time()
SHARE_BOUND = os.environ.get("SHARE_BOUND", "0") == "1"
OBJ_VAR = os.environ.get("OBJ_VAR", "")
FREE_SEARCH = os.environ.get("FREE_SEARCH", "1") == "1"

BEST, LOCK = SHARED / "best.txt", SHARED / "best.lock"


def read_best():
    try:
        return int(BEST.read_text().strip())
    except Exception:
        return None


def update_best(value):
    """Met à jour la meilleure valeur d'objectif (minimisation), protégée par un verrou."""
    SHARED.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        cur = read_best()
        if cur is None or value < cur:
            tmp = BEST.with_suffix(".tmp")
            tmp.write_text(str(value))
            tmp.replace(BEST)


def run_minizinc(extra_files, limit_s):
    cmd = ["minizinc", "--solver", SOLVER, "-p", str(CORES),
           "--output-objective", "--time-limit", str(int(limit_s * 1000))]
    if FREE_SEARCH:
        cmd.append("-f")
    cmd += [MODEL, DATA] + [str(f) for f in extra_files]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=limit_s + 30)
        out, err = p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = "timeout dur"
    elapsed = time.time() - t0

    objs = re.findall(r"_objective\s*=\s*(-?\d+)", out)
    objective = int(objs[-1]) if objs else None
    if "=====UNSATISFIABLE=====" in out:
        status = "UNSAT"
    elif "==========" in out and objective is not None:
        status = "OPTIMAL"          # solution prouvée optimale dans ce sous-problème
    elif objective is not None:
        status = "TIMEOUT_SAT"      # solution trouvée mais optimalité non prouvée
    elif "=====UNKNOWN=====" in out:
        status = "UNKNOWN"
    else:
        status = "ERROR"
    return {"status": status, "objective": objective, "seconds": round(elapsed, 3),
            "cmd": " ".join(cmd), "stdout": out, "stderr": err[-2000:]}


def save(name, res, **extra):
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{name}.out").write_text(res.pop("stdout"))
    res.update(extra)
    res.update({"name": name, "host": socket.gethostname(), "cores": CORES})
    (RESULTS / f"{name}.json").write_text(json.dumps(res, indent=2))


def claim():
    for f in sorted(QUEUE.glob("sub_*.mzn")):
        try:
            dest = CLAIMED / f.name
            os.rename(f, dest)      # atomique : un seul conteneur gagne
            return dest
        except OSError:
            continue
    return None


def worker():
    CLAIMED.mkdir(parents=True, exist_ok=True)
    done = 0
    while True:
        remaining = START_EPOCH + TIME_LIMIT_S - time.time()
        if remaining <= 1:
            print("Temps global écoulé, arrêt du worker.", flush=True)
            break
        task = claim()
        if task is None:
            print("File vide, arrêt du worker.", flush=True)
            break

        extra, tmp_bound, bound = [task], None, None
        if SHARE_BOUND and OBJ_VAR:
            bound = read_best()
            if bound is not None:
                tmp_bound = tempfile.NamedTemporaryFile("w", suffix=".mzn", delete=False)
                tmp_bound.write(f"constraint {OBJ_VAR} < {bound};\n")
                tmp_bound.close()
                extra.append(tmp_bound.name)

        limit = min(SUB_LIMIT_S, remaining)
        res = run_minizinc(extra, limit)
        if tmp_bound:
            os.unlink(tmp_bound.name)
        if res["objective"] is not None:
            update_best(res["objective"])
        save(task.stem, res, bound_used=bound)
        done += 1
        print(f"[{socket.gethostname()}] {task.stem}: {res['status']} "
              f"obj={res['objective']} {res['seconds']}s (borne={bound})", flush=True)
    print(f"{done} sous-problème(s) traité(s).", flush=True)


def baseline():
    res = run_minizinc([], TIME_LIMIT_S)
    save("baseline", res)
    print(f"baseline: {res['status']} obj={res['objective']} {res['seconds']}s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["worker", "baseline"], required=True)
    args = ap.parse_args()
    worker() if args.mode == "worker" else baseline()
