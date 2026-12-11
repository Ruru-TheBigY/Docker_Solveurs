# Résultats des tests

Temps en secondes (médiane des répétitions, génération des sous-problèmes incluse). `proved` = répétitions où l'optimalité est prouvée. `*` après un speedup = au moins une exécution non terminée (speedup non fiable). `part_du_plus_dur` = part du temps de calcul prise par le sous-problème le plus long (déséquilibre).

## golomb_10

| solver | mode | config | total_cores | strategy | share_bound | proved | median_s | min_s | max_s | objective | speedup_vs_1core | speedup_vs_same_cores | n_subs | part_du_plus_dur |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| chuffed | baseline | 1x1c | 1 | - | - | 3/3 | 6.1 | 5.9 | 8.0 | 55 | - | - | - | - |
| chuffed | split | 1x1c | 1 | parts6 | 1 | 3/3 | 11.9 | 11.4 | 12.2 | 55 | 0.51 | 0.51 | 21 | 56% |
| chuffed | split | 2x1c | 2 | parts6 | 1 | 3/3 | 8.7 | 8.5 | 8.8 | 55 | 0.70 | - | 21 | 45% |
| chuffed | split | 4x1c | 4 | parts6 | 1 | 3/3 | 8.6 | 8.4 | 8.7 | 55 | 0.71 | - | 21 | 43% |
| cp-sat | baseline | 1x1c | 1 | - | - | 3/3 | 94.8 | 92.2 | 100.2 | 55 | - | - | - | - |
| cp-sat | baseline | 1x2c | 2 | - | - | 3/3 | 23.5 | 22.1 | 23.6 | 55 | 4.04 | - | - | - |
| cp-sat | baseline | 1x4c | 4 | - | - | 3/3 | 14.9 | 14.6 | 17.5 | 55 | 6.37 | - | - | - |
| cp-sat | split | 1x1c | 1 | parts6 | 1 | 2/3 | 88.1 | 87.8 | 2118.3 | 55 | 1.08* | 1.08* | 21 | 93% |
| cp-sat | split | 2x2c | 4 | parts6 | 1 | 3/3 | 39.9 | 39.5 | 44.3 | 55 | 2.37 | 0.37 | 21 | 51% |
| cp-sat | split | 4x1c | 4 | parts6 | 1 | 3/3 | 89.2 | 86.1 | 91.7 | 55 | 1.06 | 0.17 | 21 | 53% |

## golomb_11

| solver | mode | config | total_cores | strategy | share_bound | proved | median_s | min_s | max_s | objective | speedup_vs_1core | speedup_vs_same_cores | n_subs | part_du_plus_dur |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| chuffed | baseline | 1x1c | 1 | - | - | 3/3 | 169.4 | 165.6 | 48629.6 | 72 | - | - | - | - |
| chuffed | split | 1x1c | 1 | parts6 | 1 | 3/3 | 198.5 | 197.5 | 211.5 | 72 | 0.85 | 0.85 | 21 | 98% |
| chuffed | split | 2x1c | 2 | parts6 | 1 | 3/3 | 217.4 | 208.5 | 16128.0 | 72 | 0.78 | - | 21 | 63% |
| chuffed | split | 4x1c | 4 | parts6 | 1 | 3/3 | 215.5 | 215.0 | 257.3 | 72 | 0.79 | - | 21 | 61% |
| cp-sat | baseline | 1x1c | 1 | - | - | 0/3 | 1001.6 | 1001.4 | 2035.9 | - | - | - | - | - |
| cp-sat | baseline | 1x2c | 2 | - | - | 0/3 | 1001.6 | 1001.5 | 1010.9 | - | 1.00* | - | - | - |
| cp-sat | baseline | 1x4c | 4 | - | - | 3/3 | 792.8 | 772.8 | 5174.7 | 72 | 1.26* | - | - | - |
| cp-sat | split | 1x1c | 1 | parts6 | 1 | 0/3 | 1009.4 | 1001.7 | 2878.3 | - | 0.99* | 0.99* | 21 | 100% |
| cp-sat | split | 2x2c | 4 | parts6 | 1 | 0/3 | 1002.0 | 1001.6 | 1003.8 | - | 1.00* | 0.79* | 21 | 50% |
| cp-sat | split | 4x1c | 4 | parts6 | 1 | 0/3 | 1001.6 | 1001.5 | 1002.5 | - | 1.00* | 0.79* | 21 | 49% |

## golomb_12

| solver | mode | config | total_cores | strategy | share_bound | proved | median_s | min_s | max_s | objective | speedup_vs_1core | speedup_vs_same_cores | n_subs | part_du_plus_dur |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| chuffed | baseline | 1x1c | 1 | - | - | 0/3 | 1001.5 | 1001.1 | 2875.2 | - | - | - | - | - |
| chuffed | split | 1x1c | 1 | parts6 | 1 | 0/3 | 1001.2 | 1001.1 | 1001.2 | - | 1.00* | 1.00* | 21 | 100% |
| chuffed | split | 2x1c | 2 | parts6 | 1 | 0/3 | 1001.2 | 1001.2 | 1001.3 | - | 1.00* | - | 21 | 50% |
| chuffed | split | 4x1c | 4 | parts6 | 1 | 0/3 | 1001.2 | 1001.2 | 5729.2 | - | 1.00* | - | 21 | 50% |
| cp-sat | baseline | 1x1c | 1 | - | - | 0/3 | 1001.1 | 1001.1 | 1001.3 | - | - | - | - | - |
| cp-sat | baseline | 1x2c | 2 | - | - | 0/3 | 1001.0 | 1001.0 | 1001.1 | - | 1.00* | - | - | - |
| cp-sat | baseline | 1x4c | 4 | - | - | 0/3 | 1001.0 | 1001.0 | 1001.1 | - | 1.00* | - | - | - |
| cp-sat | split | 1x1c | 1 | parts6 | 1 | 0/3 | 1001.2 | 1001.2 | 1001.2 | - | 1.00* | 1.00* | 21 | 100% |
| cp-sat | split | 2x2c | 4 | parts6 | 1 | 0/3 | 1001.3 | 1001.3 | 1001.4 | - | 1.00* | 1.00* | 21 | 50% |
| cp-sat | split | 4x1c | 4 | parts6 | 1 | 0/3 | 1001.3 | 1001.2 | 1001.3 | - | 1.00* | 1.00* | 21 | 49% |

## horaire_4

| solver | mode | config | total_cores | strategy | share_bound | proved | median_s | min_s | max_s | objective | speedup_vs_1core | speedup_vs_same_cores | n_subs | part_du_plus_dur |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| chuffed | baseline | 1x1c | 1 | - | - | 0/3 | 2.2 | 2.0 | 3.0 | - | - | - | - | - |
| chuffed | split | 1x1c | 1 | parts6 | 1 | 0/3 | 19.3 | 18.7 | 19.4 | - | 0.11* | 0.11* | 21 | 5% |
| chuffed | split | 2x1c | 2 | parts6 | 1 | 0/3 | 13.2 | 11.2 | 32.7 | - | 0.16* | - | 21 | 6% |
| chuffed | split | 4x1c | 4 | parts6 | 1 | 0/3 | 14.4 | 8.6 | 16.1 | - | 0.15* | - | 21 | 6% |
| cp-sat | baseline | 1x1c | 1 | - | - | 3/3 | 752.3 | 738.6 | 901.1 | 10 | - | - | - | - |
| cp-sat | baseline | 1x2c | 2 | - | - | 3/3 | 206.9 | 92.4 | 212.9 | 10 | 3.64 | - | - | - |
| cp-sat | baseline | 1x4c | 4 | - | - | 3/3 | 135.0 | 134.3 | 152.4 | 10 | 5.57 | - | - | - |
| cp-sat | split | 1x1c | 1 | parts6 | 1 | 0/3 | 1000.6 | 1000.6 | 1000.7 | - | 0.75* | 0.75* | 21 | 98% |
| cp-sat | split | 2x2c | 4 | parts6 | 1 | 3/3 | 520.0 | 325.4 | 703.7 | 10 | 1.45 | 0.26 | 21 | 57% |
| cp-sat | split | 4x1c | 4 | parts6 | 1 | 0/3 | 1001.1 | 1000.6 | 2045.5 | - | 0.75* | 0.13* | 21 | 49% |
