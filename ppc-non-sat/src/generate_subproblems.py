#!/usr/bin/env python3
"""Étape 1 : diviser le problème en sous-problèmes (un fichier .mzn par sous-problème).

Principe (EPS) : on découpe le domaine de quelques variables en intervalles, puis on prend
le produit cartésien. Les intervalles forment une PARTITION du domaine : l'union des
sous-problèmes redonne exactement le problème d'origine (aucune solution perdue).

Exemple : --vars "debut[1],debut[2]" --lo 0 --hi 31 --parts 4
  -> 4 intervalles par variable, 4^2 = 16 sous-problèmes.
"""
import argparse
import itertools
import json
import shutil
from pathlib import Path


def split_range(lo, hi, parts):
    size = hi - lo + 1
    parts = max(1, min(parts, size))
    base, extra = divmod(size, parts)
    out, start = [], lo
    for k in range(parts):
        length = base + (1 if k < extra else 0)
        out.append((start, start + length - 1))
        start += length
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vars", required=True,
                    help='Expressions MiniZinc à découper, séparées par des virgules, ex: "debut[1],debut[2]"')
    ap.add_argument("--lo", type=int, required=True, help="Borne inférieure du domaine (incluse)")
    ap.add_argument("--hi", type=int, required=True, help="Borne supérieure du domaine (incluse)")
    ap.add_argument("--parts", type=int, default=4, help="Nombre d'intervalles par variable")
    ap.add_argument("--cuts", default="",
                    help="bornes hautes des tranches, séparées par des virgules (tranches non uniformes), "
                         "ex: 3,6,9,13,20 avec --lo 1 --hi 50 -> [1-3] [4-6] [7-9] [10-13] [14-20] [21-50]. "
                         "Remplace --parts. Utile quand la difficulté est concentrée sur les petites valeurs.")
    ap.add_argument("--ordered", action="store_true",
                    help="les variables sont triées dans le modèle (v1 <= v2 <= ...) : "
                         "on supprime les combinaisons d'intervalles impossibles")
    ap.add_argument("--outdir", default="work/subs")
    args = ap.parse_args()

    variables = [v.strip() for v in args.vars.split(",") if v.strip()]
    if args.cuts:
        ups = sorted({int(c) for c in args.cuts.split(",") if c.strip()})
        ups = [u for u in ups if args.lo <= u < args.hi] + [args.hi]
        intervals, start = [], args.lo
        for u in ups:
            intervals.append((start, u))
            start = u + 1
    else:
        intervals = split_range(args.lo, args.hi, args.parts)

    out = Path(args.outdir)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    manifest = []
    skipped = 0
    i = 0
    for combo in itertools.product(intervals, repeat=len(variables)):
        # variables triées : si le début de l'intervalle de v_k dépasse la fin de celui de v_k+1,
        # la combinaison est forcément infaisable -> inutile de la générer
        if args.ordered and any(combo[k][0] > combo[k + 1][1] for k in range(len(combo) - 1)):
            skipped += 1
            continue
        name = f"sub_{i:04d}"
        i += 1
        lines = [f"% {name}"]
        for var, (a, b) in zip(variables, combo):
            lines.append(f"constraint {var} >= {a} /\\ {var} <= {b};")
        (out / f"{name}.mzn").write_text("\n".join(lines) + "\n")
        manifest.append({"name": name, "ranges": {v: list(c) for v, c in zip(variables, combo)}})

    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"{len(manifest)} sous-problèmes générés dans {out}/ "
          f"({len(intervals)} intervalles ^ {len(variables)} variables, {skipped} combinaisons écartées)")


if __name__ == "__main__":
    main()
