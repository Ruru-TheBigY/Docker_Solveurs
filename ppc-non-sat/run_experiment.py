#!/usr/bin/env python3
"""Lance toute l'expérience : division -> baseline -> conteneurs parallèles -> comparaison.

Exemple :
  python3 run_experiment.py --vars "debut[1],debut[2]" --lo 0 --hi 31 --parts 4 \
      --workers 2 --cores 2 --time-limit 300 --sub-limit 60
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"


def sh(cmd, **kw):
    print("$", " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT, check=kw.pop("check", True), **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="horaire.mzn", help="fichier dans work/model/")
    ap.add_argument("--data", default="bench_A.dzn", help="fichier dans work/model/")
    ap.add_argument("--vars", required=True, help='variables à découper, ex: "debut[1],debut[2]"')
    ap.add_argument("--lo", type=int, required=True)
    ap.add_argument("--hi", type=int, required=True)
    ap.add_argument("--parts", type=int, default=4)
    ap.add_argument("--cuts", default="", help="tranches non uniformes (voir generate_subproblems.py)")
    ap.add_argument("--ordered", action="store_true", help="variables triées dans le modèle")
    ap.add_argument("--workers", type=int, default=2, help="nombre de conteneurs")
    ap.add_argument("--cores", type=int, default=2, help="cœurs par conteneur")
    ap.add_argument("--time-limit", type=int, default=300, help="temps global (s), baseline et parallèle")
    ap.add_argument("--sub-limit", type=int, default=60, help="plafond par sous-problème (s)")
    ap.add_argument("--share-bound", action="store_true", help="partager la meilleure borne entre workers")
    ap.add_argument("--obj-var", default="", help="variable d'objectif MiniZinc (requis avec --share-bound)")
    ap.add_argument("--skip-baseline", action="store_true")
    ap.add_argument("--skip-parallel", action="store_true")
    args = ap.parse_args()

    if args.share_bound and not args.obj_var:
        sys.exit("--share-bound nécessite --obj-var (nom de la variable minimisée dans ton .mzn)")
    for f in (args.model, args.data):
        if not (WORK / "model" / f).exists():
            sys.exit(f"Fichier manquant : work/model/{f} (copie ton modèle et ton .dzn dedans)")

    env = os.environ.copy()
    env.update({
        "MODEL": f"/work/model/{args.model}", "DATA": f"/work/model/{args.data}",
        "TIME_LIMIT_S": str(args.time_limit), "SUB_LIMIT_S": str(args.sub_limit),
        "WORKER_CORES": str(args.cores), "BASELINE_CORES": str(args.workers * args.cores),
        "SHARE_BOUND": "1" if args.share_bound else "0", "OBJ_VAR": args.obj_var,
        "UID": str(getattr(os, "getuid", lambda: 1000)()),
        "GID": str(getattr(os, "getgid", lambda: 1000)()),
    })
    results = WORK / "results"
    results.mkdir(parents=True, exist_ok=True)

    sh(["docker", "compose", "build"], env=env)

    # ---- Étape 1 : division (temps mesuré) ----
    t0 = time.time()
    sh([sys.executable, "src/generate_subproblems.py", "--vars", args.vars, "--lo", str(args.lo),
        "--hi", str(args.hi), "--parts", str(args.parts), "--outdir", str(WORK / "subs")] + (["--ordered"] if args.ordered else [])
       + (["--cuts", args.cuts] if args.cuts else []))
    generation_s = round(time.time() - t0, 3)

    # ---- Référence : 1 conteneur, tous les cœurs ----
    if not args.skip_baseline:
        (results / "baseline.json").unlink(missing_ok=True)
        sh(["docker", "compose", "--profile", "baseline", "run", "--rm", "baseline"], env=env)

    # ---- Étape 2 : N conteneurs ----
    if not args.skip_parallel:
        for d in ("queue", "claimed", "shared"):
            shutil.rmtree(WORK / d, ignore_errors=True)
        for p in results.glob("sub_*"):
            p.unlink()
        shutil.copytree(WORK / "subs", WORK / "queue", ignore=shutil.ignore_patterns("manifest.json"))
        (WORK / "claimed").mkdir(exist_ok=True)
        (WORK / "shared").mkdir(exist_ok=True)

        env["START_EPOCH"] = str(time.time())
        t1 = time.time()
        sh(["docker", "compose", "up", "worker", "--scale", f"worker={args.workers}",
            "--no-build", "--no-log-prefix"], env=env)
        solve_wall = round(time.time() - t1, 3)
        sh(["docker", "compose", "down"], env=env, check=False)
        (results / "run_parallel.json").write_text(json.dumps({
            "generation_s": generation_s, "solve_wall_s": solve_wall,
            "workers": args.workers, "cores": args.cores, "share_bound": args.share_bound}, indent=2))

    sh([sys.executable, "src/aggregate.py", str(results)])


if __name__ == "__main__":
    main()
