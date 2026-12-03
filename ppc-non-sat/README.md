# Résolution parallèle MiniZinc / CP-SAT avec Docker (EPS)

Deux temps :
1. **Diviser** le problème → un fichier `.mzn` par sous-problème (`work/subs/`)
2. **Résoudre** chaque sous-problème dans des conteneurs Docker différents → comparer au solveur seul

## Structure
```
Dockerfile, docker-compose.yml, run_experiment.py
src/generate_subproblems.py   # étape 1 : découpage (partition des domaines)
src/worker.py                 # étape 2 : worker (baseline ou pioche dans la file)
src/aggregate.py              # comparaison finale
work/model/                   # <-- mets ici horaire.mzn et bench_A.dzn
work/subs, queue, claimed, results, shared   # générés
```

## Utilisation
1. Copie `horaire.mzn` et `bench_A.dzn` dans `work/model/`.
2. Vérifie le solveur : `docker compose run --rm --entrypoint minizinc worker --solvers`
   (cherche CP-SAT ; sinon change `SOLVER` dans `docker-compose.yml`, ex. `gecode`).
3. Lance :
```bash
python3 run_experiment.py --vars "debut[1],debut[2]" --lo 0 --hi 31 --parts 4 \
    --workers 2 --cores 2 --time-limit 300 --sub-limit 60
```
   - 4 intervalles × 2 variables = 16 sous-problèmes, répartis sur 2 conteneurs de 2 cœurs
   - la baseline utilise 1 conteneur de `workers × cores` = 4 cœurs (comparaison équitable)

Adapte `--vars`, `--lo`, `--hi` à ton modèle : ce sont les expressions MiniZinc à découper et
la plage de valeurs de leur domaine. **Les intervalles doivent couvrir tout le domaine** (c'est le cas
si `--lo/--hi` sont les vrais bornes de la variable).

## Borne partagée (optimisation)
```bash
python3 run_experiment.py ... --share-bound --obj-var cout
```
`cout` = la variable minimisée dans ton `solve minimize cout;`. Chaque worker, avant un nouveau
sous-problème, ajoute `constraint cout < meilleure_valeur;`. Compare avec/sans pour ton rapport.

## Conseils
- Beaucoup plus de sous-problèmes que de conteneurs (ex. 16 à 100 pour 2–4 conteneurs).
- Un sous-problème `TIMEOUT_SAT` ou `UNKNOWN` veut dire qu'il n'est pas prouvé : le résultat global
  n'est alors pas prouvé optimal (la ligne « preuve d'optimalité globale » le dit).
- Le temps de génération est inclus dans le speedup affiché.
- Les résultats détaillés sont dans `work/results/*.json` et `*.out`.
