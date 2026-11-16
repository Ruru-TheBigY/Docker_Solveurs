
from itertools import product

N = 9
VALUES = range(1, N * N + 1)
MAGIC_SUM = N * (N * N + 1) // 2

NB_CELLS = N * N
NB_VALUES = N * N

clauses = []

def var(cell, value):
    """Identifiant DIMACS de la variable booléenne."""
    return cell * NB_VALUES + value

# 1. Chaque case contient au moins une valeur
for cell in range(NB_VALUES):
    clauses.append([var(cell, v) for v in VALUES])

# 2. Chaque case contient au plus une valeur
for cell in range(NB_VALUES):
    for a, b in product(VALUES, repeat=2):
        if a < b:
            clauses.append([
                -var(cell, a),
                -var(cell, b)
            ])

# 3. Chaque valeur apparaît au moins une fois
for value in VALUES:
    clauses.append([
        var(cell, value)
        for cell in range(NB_CELLS)
    ])

# 3. Chaque valeur apparaît au plus une fois
for value in VALUES:
    for c1 in range(9):
        for c2 in range(c1 + 1, 9):
            clauses.append([
                -var(c1, value),
                -var(c2, value)
            ])

# Construction des lignes, colonnes et diagonales
lines = []

# Lignes
for i in range(N):
    lines.append([i * N + j for j in range(N)])

# Colonnes
for j in range(N):
    lines.append([i * N + j for i in range(N)])

# Diagonales
lines.append([i * N + i for i in range(N)])
lines.append([i * N + (N - 1 - i) for i in range(N)])

# 4. Contraindre les sommes à 15
for line in lines:
    for values in product(VALUES, repeat=3):
        if sum(values) != MAGIC_SUM:
            clauses.append([
                -var(cell, value)
                for cell, value in zip(line, values)
            ])

# 5. Écriture DIMACS
with open("carre_magique.cnf", "w") as f:
    f.write(f"p cnf 81 {len(clauses)}\n")

    for clause in clauses:
        f.write(" ".join(map(str, clause)) + " 0\n")

print("Fichier CNF généré !")
print("Nombre de variables :", 81)
print("Nombre de clauses :", len(clauses))
