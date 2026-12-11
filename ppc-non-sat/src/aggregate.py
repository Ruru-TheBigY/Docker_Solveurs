#!/usr/bin/env python3
"""Agrège les résultats : baseline vs parallèle (wall-clock mesuré par run_experiment.py)."""
import json
import sys
from pathlib import Path

RESULTS = Path(sys.argv[1] if len(sys.argv) > 1 else "work/results")
QUEUE = RESULTS.parent / "queue"


def load(p):
    return json.loads(p.read_text())


def main():
    base = load(RESULTS / "baseline.json") if (RESULTS / "baseline.json").exists() else None
    run = load(RESULTS / "run_parallel.json") if (RESULTS / "run_parallel.json").exists() else None
    subs = [load(p) for p in sorted(RESULTS.glob("sub_*.json"))]
    left = len(list(QUEUE.glob("sub_*.mzn"))) if QUEUE.exists() else 0

    print("=" * 60)
    if base:
        print(f"BASELINE ({base['cores']} cœurs, 1 conteneur)")
        print(f"  statut={base['status']}  objectif={base['objective']}  temps={base['seconds']} s")

    if subs:
        objs = [s["objective"] for s in subs if s["objective"] is not None]
        best = min(objs) if objs else None
        statuses = {}
        for s in subs:
            statuses[s["status"]] = statuses.get(s["status"], 0) + 1
        complete = (left == 0 and best is not None
                    and all(s["status"] in ("OPTIMAL", "UNSAT") for s in subs))
        if best is None:
            print("  ATTENTION : aucune solution trouvée dans les sous-problèmes -> le découpage est")
            print("  probablement incorrect (domaine ou variables mal choisis). Résultat non significatif.")
        busy = {}
        for s in subs:
            busy[s["host"]] = busy.get(s["host"], 0) + s["seconds"]
        print(f"PARALLÈLE ({len(busy)} conteneurs, {subs[0]['cores']} cœurs chacun)")
        print(f"  sous-problèmes traités={len(subs)}  restants en file={left}")
        print(f"  statuts={statuses}")
        print(f"  meilleur objectif={best}  preuve d'optimalité globale={'OUI' if complete else 'NON'}")
        print(f"  temps CPU occupé par conteneur: " +
              ", ".join(f"{h[:6]}={t:.1f}s" for h, t in busy.items()))
        if run:
            print(f"  temps mur résolution={run['solve_wall_s']} s  "
                  f"(+ génération {run['generation_s']} s)")
            total = run['solve_wall_s'] + run['generation_s']
            if base and best is not None and base["objective"] is not None:
                print(f"\nSPEEDUP (baseline / parallèle, génération incluse) = "
                      f"{base['seconds'] / total:.2f}x")
                if base["objective"] is not None and best is not None:
                    print(f"Écart objectif parallèle - baseline = {best - base['objective']} "
                          f"(≤0 : au moins aussi bon)")
    print("=" * 60)


if __name__ == "__main__":
    main()
