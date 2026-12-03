#!/usr/bin/env python3
"""Lance TOUS les tests (instances x solveurs x configurations x répétitions) et produit les tableaux.

Sorties (dossier benchmark/) :
  raw.csv      une ligne par exécution (reprise automatique si tu relances après une interruption)
  summary.csv  une ligne par configuration (médiane des répétitions, speedups)
  summary.md   les mêmes tableaux en Markdown (un tableau par instance)
  logs/        sortie brute de docker compose pour chaque exécution

Exemples :
  python3 run_benchmark.py --dry-run                      # voir le plan et la durée maximale
  python3 run_benchmark.py --only golomb_10 --repeats 1   # petit essai
  python3 run_benchmark.py                                # tout (long)
  python3 run_benchmark.py --summary-only                 # recalculer les tableaux depuis raw.csv
"""
import argparse
import csv
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
RESULTS = WORK / "results"
OUT = ROOT / "benchmark"
RAW, SUMMARY_CSV, SUMMARY_MD, LOGS = OUT / "raw.csv", OUT / "summary.csv", OUT / "summary.md", OUT / "logs"

# --------------------------------------------------------------------------------------
# CONFIGURATION (à adapter)
# --------------------------------------------------------------------------------------
# hi = plus grande valeur possible des variables découpées (voir explications précédentes).
#  - horaire : T - 27 (ici T = 96 supposé : vérifie dans bench_A.dzn)
#  - golomb  : la valeur m du .dzn
INSTANCES = {
    "horaire_4": dict(model="horaire.mzn", data="bench_4.dzn", vars="debut[1],debut[N]",
                      lo=1, hi=69, ordered=True, obj_var="total_ecart", parts=6),
    "golomb_10": dict(model="golomb.mzn", data="golomb_10.dzn", vars="mark[2],mark[n]-mark[n-1]",
                      lo=1, hi=60, ordered=True, obj_var="longueur", parts=6, cuts="3,6,9,13,20"),
    "golomb_11": dict(model="golomb.mzn", data="golomb_11.dzn", vars="mark[2],mark[n]-mark[n-1]",
                      lo=1, hi=80, ordered=True, obj_var="longueur", parts=6, cuts="3,6,9,13,20"),
    "golomb_12": dict(model="golomb.mzn", data="golomb_12.dzn", vars="mark[2],mark[n]-mark[n-1]",
                      lo=1, hi=95, ordered=True, obj_var="longueur", parts=6, cuts="3,6,9,13,20"),
}

# Pour chaque solveur : cœurs testés pour la baseline, et (workers, cœurs par worker) pour le découpage.
SOLVERS = {
    "chuffed": dict(baselines=[1], splits=[(1, 1), (2, 1), (4, 1)]),
    "cp-sat": dict(baselines=[1, 2, 4], splits=[(1, 1), (2, 2), (4, 1)]),
    # "gecode": dict(baselines=[1, 4], splits=[(1, 1), (4, 1)]),
}

FIELDS = ["instance", "solver", "mode", "workers", "cores", "total_cores", "strategy", "share_bound",
          "rep", "n_subs", "processed", "proved", "status", "objective", "total_s", "wall_s", "gen_s",
          "sum_cpu_s", "max_sub_s", "n_unknown", "time_limit_s", "timestamp"]


# --------------------------------------------------------------------------------------
# Plan des exécutions
# --------------------------------------------------------------------------------------
def build_plan(args):
    names = [n for n in INSTANCES if not args.only or n in args.only.split(",")]
    solvers = [s for s in SOLVERS if not args.solvers or s in args.solvers.split(",")]
    plan = []
    for name in names:
        inst = INSTANCES[name]
        strategies = [dict(label=f"parts{inst['parts']}", parts=inst["parts"])]
        if args.with_cuts and inst.get("cuts"):
            strategies.append(dict(label="cuts", cuts=inst["cuts"]))
        shares = [True, False] if args.both_bounds else [True]
        for solver in solvers:
            for rep in range(1, args.repeats + 1):
                for c in SOLVERS[solver]["baselines"]:
                    plan.append(dict(instance=name, solver=solver, mode="baseline", workers=1, cores=c,
                                     strategy="-", share_bound="-", rep=rep))
                for (w, c) in SOLVERS[solver]["splits"]:
                    for st in strategies:
                        for sh in shares:
                            plan.append(dict(instance=name, solver=solver, mode="split", workers=w, cores=c,
                                             strategy=st["label"], share_bound=str(int(sh)), rep=rep, _st=st))
    return plan


def run_key(p):
    return (p["instance"], p["solver"], p["mode"], str(p["workers"]), str(p["cores"]),
            p["strategy"], str(p["share_bound"]), str(p["rep"]))


def row_key(r):
    return (r["instance"], r["solver"], r["mode"], r["workers"], r["cores"],
            r["strategy"], r["share_bound"], r["rep"])


# --------------------------------------------------------------------------------------
# Exécution Docker
# --------------------------------------------------------------------------------------
def host_cpus():
    try:
        out = subprocess.run(["docker", "info", "--format", "{{.NCPU}}"], capture_output=True, text=True, timeout=30)
        return int(out.stdout.strip())
    except Exception:
        return os.cpu_count() or 1


def base_env(inst, solver, args):
    env = os.environ.copy()
    env.update({
        "MODEL": f"/work/model/{inst['model']}", "DATA": f"/work/model/{inst['data']}",
        "SOLVER": solver, "TIME_LIMIT_S": str(args.time_limit), "SUB_LIMIT_S": str(args.time_limit),
        "FREE_SEARCH": str(args.free_search), "START_EPOCH": "0", "SHARE_BOUND": "0", "OBJ_VAR": "",
        "UID": str(getattr(os, "getuid", lambda: 1000)()), "GID": str(getattr(os, "getgid", lambda: 1000)()),
    })
    return env


def clean_runtime():
    for d in ("queue", "claimed", "shared"):
        shutil.rmtree(WORK / d, ignore_errors=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    for pat in ("sub_*", "baseline.*", "run_parallel.json"):
        for f in RESULTS.glob(pat):
            f.unlink()


def docker(cmd, env, log, timeout):
    log.write(f"\n$ {' '.join(cmd)}\n")
    log.flush()
    try:
        return subprocess.run(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=timeout).returncode
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "compose", "down"], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        return -999


_generated = {}


def ensure_subs(name, inst, st):
    key = (name, st["label"])
    if key in _generated:
        return _generated[key]
    d = WORK / "subs_cache" / f"{name}_{st['label']}"
    cmd = [sys.executable, "src/generate_subproblems.py", "--vars", inst["vars"], "--lo", str(inst["lo"]),
           "--hi", str(inst["hi"]), "--outdir", str(d)]
    cmd += ["--cuts", st["cuts"]] if st.get("cuts") else ["--parts", str(st["parts"])]
    if inst.get("ordered"):
        cmd.append("--ordered")
    t0 = time.time()
    subprocess.run(cmd, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    gen_s = round(time.time() - t0, 3)
    n = len(list(d.glob("sub_*.mzn")))
    _generated[key] = (d, gen_s, n)
    return _generated[key]


def new_row(p, args):
    return {"instance": p["instance"], "solver": p["solver"], "mode": p["mode"], "workers": p["workers"],
            "cores": p["cores"], "total_cores": p["workers"] * p["cores"], "strategy": p["strategy"],
            "share_bound": p["share_bound"], "rep": p["rep"], "n_subs": 1, "processed": 1, "proved": 0,
            "status": "", "objective": "", "total_s": "", "wall_s": "", "gen_s": 0, "sum_cpu_s": "",
            "max_sub_s": "", "n_unknown": 0, "time_limit_s": args.time_limit,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}


def run_baseline(p, inst, args, log):
    clean_runtime()
    env = base_env(inst, p["solver"], args)
    env["BASELINE_CORES"] = str(p["cores"])
    t0 = time.time()
    rc = docker(["docker", "compose", "--profile", "baseline", "run", "--rm", "baseline"], env, log,
                args.time_limit + 600)
    wall = round(time.time() - t0, 3)
    row = new_row(p, args)
    row["wall_s"] = row["total_s"] = wall
    f = RESULTS / "baseline.json"
    if rc != 0 or not f.exists():
        row["status"] = "ECHEC_DOCKER"
        return row
    j = json.loads(f.read_text())
    row["status"] = j["status"]
    row["proved"] = int(j["status"] == "OPTIMAL")
    row["objective"] = "" if j["objective"] is None else j["objective"]
    row["sum_cpu_s"] = row["max_sub_s"] = j["seconds"]
    row["n_unknown"] = int(j["status"] not in ("OPTIMAL", "UNSAT"))
    return row


def run_split(p, inst, args, log):
    d, gen_s, n_subs = ensure_subs(p["instance"], inst, p["_st"])
    clean_runtime()
    shutil.copytree(d, WORK / "queue", ignore=shutil.ignore_patterns("manifest.json"))
    (WORK / "claimed").mkdir(exist_ok=True)
    (WORK / "shared").mkdir(exist_ok=True)
    env = base_env(inst, p["solver"], args)
    share = p["share_bound"] == "1"
    env.update({"WORKER_CORES": str(p["cores"]), "SHARE_BOUND": "1" if share else "0",
                "OBJ_VAR": inst["obj_var"] if share else "", "START_EPOCH": str(time.time())})
    t0 = time.time()
    rc = docker(["docker", "compose", "up", "worker", "--scale", f"worker={p['workers']}", "--no-build",
                 "--no-log-prefix"], env, log, args.time_limit + 600)
    wall = round(time.time() - t0, 3)
    docker(["docker", "compose", "down"], env, log, 120)

    row = new_row(p, args)
    row["n_subs"], row["gen_s"] = n_subs, gen_s
    row["wall_s"] = wall
    row["total_s"] = round(wall + gen_s, 3)
    subs = [json.loads(f.read_text()) for f in sorted(RESULTS.glob("sub_*.json"))]
    left = len(list((WORK / "queue").glob("sub_*.mzn")))
    row["processed"] = len(subs)
    if rc != 0 and not subs:
        row["status"] = "ECHEC_DOCKER"
        return row
    objs = [s["objective"] for s in subs if s["objective"] is not None]
    best = min(objs) if objs else None
    row["objective"] = "" if best is None else best
    row["sum_cpu_s"] = round(sum(s["seconds"] for s in subs), 3)
    row["max_sub_s"] = round(max((s["seconds"] for s in subs), default=0), 3)
    row["n_unknown"] = sum(s["status"] not in ("OPTIMAL", "UNSAT") for s in subs)
    complete = (left == 0 and len(subs) == n_subs and best is not None and row["n_unknown"] == 0)
    row["proved"] = int(complete)
    row["status"] = "PROUVE" if complete else f"INCOMPLET({len(subs)}/{n_subs},{row['n_unknown']}non_prouves)"
    return row


# --------------------------------------------------------------------------------------
# CSV / tableaux
# --------------------------------------------------------------------------------------
def read_rows():
    if not RAW.exists():
        return []
    with open(RAW, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_row(row):
    OUT.mkdir(parents=True, exist_ok=True)
    new = not RAW.exists()
    with open(RAW, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def med(vals):
    vals = [float(v) for v in vals if v not in ("", None)]
    return statistics.median(vals) if vals else None


def fmt(x, nd=1):
    return "-" if x is None else f"{x:.{nd}f}"


def summarize(rows):
    groups = {}
    for r in rows:
        k = (r["instance"], r["solver"], r["mode"], int(r["workers"]), int(r["cores"]),
             r["strategy"], r["share_bound"])
        groups.setdefault(k, []).append(r)

    stats = {}
    for k, rs in groups.items():
        times = [float(r["total_s"]) for r in rs if r["total_s"] != ""]
        proved = [r for r in rs if r["proved"] == "1"]
        objs = sorted({int(float(r["objective"])) for r in proved if r["objective"] != ""})
        stats[k] = dict(rows=rs, n=len(rs), n_proved=len(proved), median=med(times),
                        tmin=min(times) if times else None, tmax=max(times) if times else None,
                        objs=objs, n_subs=int(rs[0]["n_subs"]), sum_cpu=med([r["sum_cpu_s"] for r in rs]),
                        max_sub=med([r["max_sub_s"] for r in rs]))

    # baselines de référence : (instance, solveur, cœurs totaux)
    ref = {}
    for k, s in stats.items():
        if k[2] == "baseline":
            ref[(k[0], k[1], k[3] * k[4])] = s

    def speedup(s, key, cores):
        b = ref.get((key[0], key[1], cores))
        if not b or not b["median"] or not s["median"]:
            return "-"
        val = b["median"] / s["median"]
        reliable = (b["n_proved"] == b["n"]) and (s["n_proved"] == s["n"])
        return f"{val:.2f}" + ("" if reliable else "*")

    out = []
    for k, s in stats.items():
        inst, solver, mode, w, c, strat, share = k
        total = w * c
        conc = "-" if not s["sum_cpu"] or not s["max_sub"] or mode == "baseline" else f"{100 * s['max_sub'] / s['sum_cpu']:.0f}%"
        out.append({
            "instance": inst, "solver": solver, "mode": mode, "config": f"{w}x{c}c", "total_cores": total,
            "strategy": strat, "share_bound": share, "reps": s["n"], "proved": f"{s['n_proved']}/{s['n']}",
            "median_s": fmt(s["median"]), "min_s": fmt(s["tmin"]), "max_s": fmt(s["tmax"]),
            "objective": ("/".join(map(str, s["objs"])) if len(s["objs"]) == 1 else ("INCOHERENT" if s["objs"] else "-")),
            "speedup_vs_1core": "-" if mode == "baseline" and total == 1 else speedup(s, k, 1),
            "speedup_vs_same_cores": "-" if mode == "baseline" else speedup(s, k, total),
            "n_subs": s["n_subs"] if mode == "split" else "-",
            "part_du_plus_dur": conc,
        })
    out.sort(key=lambda r: (r["instance"], r["solver"], r["mode"] != "baseline", r["total_cores"], r["config"],
                            r["strategy"], r["share_bound"]))

    # contrôle de cohérence : un même problème doit avoir un seul optimum prouvé
    warnings = []
    for inst in sorted({r["instance"] for r in rows}):
        vals = {int(float(r["objective"])) for r in rows
                if r["instance"] == inst and r["proved"] == "1" and r["objective"] != ""}
        if len(vals) > 1:
            warnings.append(f"ATTENTION {inst} : optima prouvés différents {sorted(vals)} -> résultats mélangés "
                            f"(ancienne baseline, mauvais --hi, mauvaises variables ?)")
    return out, warnings


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(str(r[h]) for h in headers) + " |" for r in rows]
    return "\n".join(lines)


def write_summaries():
    rows = read_rows()
    if not rows:
        print("Aucun résultat dans benchmark/raw.csv")
        return
    summary, warnings = summarize(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)
    heads = ["solver", "mode", "config", "total_cores", "strategy", "share_bound", "proved", "median_s", "min_s",
             "max_s", "objective", "speedup_vs_1core", "speedup_vs_same_cores", "n_subs", "part_du_plus_dur"]
    md = ["# Résultats des tests", "",
          "Temps en secondes (médiane des répétitions, génération des sous-problèmes incluse). "
          "`proved` = répétitions où l'optimalité est prouvée. `*` après un speedup = au moins une exécution "
          "non terminée (speedup non fiable). `part_du_plus_dur` = part du temps de calcul prise par le "
          "sous-problème le plus long (déséquilibre).", ""]
    for inst in sorted({r["instance"] for r in summary}):
        md += [f"## {inst}", "", md_table(heads, [r for r in summary if r["instance"] == inst]), ""]
    if warnings:
        md += ["## Avertissements", ""] + [f"- {w}" for w in warnings] + [""]
    SUMMARY_MD.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    print(f"\nFichiers : {SUMMARY_CSV}, {SUMMARY_MD}, {RAW}")


# --------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="", help="instances à lancer, séparées par des virgules (ex: golomb_10,golomb_11)")
    ap.add_argument("--solvers", default="", help="solveurs à lancer (ex: chuffed ou cp-sat,chuffed)")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--time-limit", type=int, default=600, help="limite par exécution (s), baseline et découpage")
    ap.add_argument("--free-search", type=int, default=1, choices=[0, 1])
    ap.add_argument("--both-bounds", action="store_true", help="tester borne partagée activée ET désactivée")
    ap.add_argument("--with-cuts", action="store_true", help="ajouter le découpage par tranches non uniformes (--cuts)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--fresh", action="store_true", help="effacer benchmark/raw.csv avant de commencer")
    args = ap.parse_args()

    if args.summary_only:
        write_summaries()
        return
    if args.fresh and RAW.exists():
        RAW.unlink()

    plan = build_plan(args)
    ncpu = host_cpus() if not args.dry_run else (os.cpu_count() or 1)
    done = {row_key(r) for r in read_rows()}
    todo, skipped = [], []
    for p in plan:
        if p["workers"] * p["cores"] > ncpu:
            skipped.append(p)
        elif run_key(p) not in done:
            todo.append(p)

    print(f"{len(plan)} exécutions prévues, {len(plan) - len(todo) - len(skipped)} déjà faites, "
          f"{len(todo)} à faire, {len(skipped)} ignorées (plus de cœurs que les {ncpu} de Docker).")
    print(f"Durée maximale (si tout atteint la limite de {args.time_limit}s) : "
          f"{len(todo) * args.time_limit / 3600:.1f} h. En pratique beaucoup moins.")
    if args.dry_run:
        for p in todo:
            print(f"  {p['instance']:10s} {p['solver']:8s} {p['mode']:8s} {p['workers']}x{p['cores']}c "
                  f"{p['strategy']:8s} bound={p['share_bound']} rep={p['rep']}")
        return

    LOGS.mkdir(parents=True, exist_ok=True)
    subprocess.run(["docker", "compose", "build"], cwd=ROOT, check=True)

    for i, p in enumerate(todo, 1):
        inst = INSTANCES[p["instance"]]
        missing = [f for f in (inst["model"], inst["data"]) if not (WORK / "model" / f).exists()]
        if missing:
            print(f"[{i}/{len(todo)}] ignoré : fichier manquant dans work/model/ : {missing}")
            continue
        label = (f"{p['instance']} {p['solver']} {p['mode']} {p['workers']}x{p['cores']}c "
                 f"{p['strategy']} bound={p['share_bound']} rep={p['rep']}")
        print(f"[{i}/{len(todo)}] {label} ...", end=" ", flush=True)
        log_name = label.replace(" ", "_").replace("=", "") + ".log"
        with open(LOGS / log_name, "w", encoding="utf-8") as log:
            row = run_baseline(p, inst, args, log) if p["mode"] == "baseline" else run_split(p, inst, args, log)
        append_row(row)
        print(f"{row['status']}  obj={row['objective']}  {row['total_s']} s")

    clean_runtime()
    write_summaries()


if __name__ == "__main__":
    main()
