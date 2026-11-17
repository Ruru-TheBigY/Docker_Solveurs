
from itertools import combinations
from pathlib import Path

# ============================================================
# PARAMÈTRES
# ============================================================

N = 13
VALUES = range(1, N * N + 1)
MAGIC_SUM = N * (N * N + 1) // 2

NB_CELLS = N * N
NB_VALUES = N * N

OUTPUT = Path("instances/carre_magique_13.cnf")

clauses = []
next_var = NB_CELLS * NB_VALUES + 1


# ============================================================
# GESTION DES VARIABLES
# ============================================================

def var(cell, value):
    """Variable indiquant que la case cell contient value."""
    return cell * NB_VALUES + value


def new_var():
    global next_var
    result = next_var
    next_var += 1
    return result


def add_clause(clause):
    clauses.append(clause)


# ============================================================
# CONTRAINTES DE CARDINALITÉ
# ============================================================

def exactly_one(literals):
    """Impose exactement un littéral vrai."""
    add_clause(literals)

    for a, b in combinations(literals, 2):
        add_clause([-a, -b])


# ============================================================
# ENCODAGE D'UN ADDITIONNEUR BINAIRE
# ============================================================

def xor_gate(a, b):
    """Crée z = a XOR b."""
    z = new_var()

    add_clause([-a, -b, -z])
    add_clause([a, b, -z])
    add_clause([a, -b, z])
    add_clause([-a, b, z])

    return z


def and_gate(a, b):
    """Crée z = a AND b."""
    z = new_var()

    add_clause([-a, -b, z])
    add_clause([a, -z])
    add_clause([b, -z])

    return z


def or_gate(a, b):
    """Crée z = a OR b."""
    z = new_var()

    add_clause([a, b, -z])
    add_clause([-a, z])
    add_clause([-b, z])

    return z


def full_adder(a, b, carry):
    """Additionne trois bits : somme et retenue."""
    ab = xor_gate(a, b)
    result = xor_gate(ab, carry)

    c1 = and_gate(a, b)
    c2 = and_gate(ab, carry)

    carry_out = or_gate(c1, c2)

    return result, carry_out


def binary_constant(value, width):
    return [
        (value >> i) & 1
        for i in range(width)
    ]


def add_binary_constants(bits, constant):
    """
    Ajoute une constante à un nombre binaire.
    bits : bits du nombre, du moins significatif au plus significatif.
    """
    carry = 0
    result = []

    for i, bit in enumerate(bits):
        const_bit = (constant >> i) & 1

        if const_bit == 0:
            if carry == 0:
                result.append(bit)
            elif carry == 1:
                result.append(-bit)
                carry = 0
            else:
                s, carry = full_adder(bit, carry, 0)
                result.append(s)

        else:
            if carry == 0:
                result.append(-bit)
                carry = 1
            elif carry == 1:
                result.append(bit)
                carry = 1
            else:
                s, carry = full_adder(bit, carry, 1)
                result.append(s)

    return result


# ============================================================
# ENCODAGE DES SOMMES
# ============================================================

WIDTH = 10


def encode_magic_sum(cells):
    """
    Impose que la somme des valeurs des cases soit MAGIC_SUM.

    Chaque case utilise un encodage one-hot.
    Les valeurs sont converties en bits puis additionnées.
    """

    total = [0] * WIDTH

    for cell in cells:

        # Bits de la valeur sélectionnée dans cette case
        value_bits = []

        for bit in range(7):
            candidates = [
                var(cell, value)
                for value in VALUES
                if (value >> bit) & 1
            ]

            bit_var = new_var()

            # bit_var équivaut au OU des variables candidates
            for candidate in candidates:
                add_clause([-candidate, bit_var])

            add_clause(
                [-bit_var] + candidates
            )

            value_bits.append(bit_var)

        # Addition de cette valeur au total
        carry = 0
        new_total = []

        for bit in range(WIDTH):

            a = total[bit]

            b = value_bits[bit] if bit < 7 else 0

            if a == 0 and b == 0:
                if carry == 0:
                    result = 0
                    carry = 0
                else:
                    result = carry
                    carry = 0

            elif a == 0:
                if carry == 0:
                    result = b
                    carry = 0
                else:
                    result, carry = full_adder(b, carry, 0)

            elif b == 0:
                if carry == 0:
                    result = a
                    carry = 0
                else:
                    result, carry = full_adder(a, carry, 0)

            else:
                if carry == 0:
                    result = xor_gate(a, b)
                    carry = and_gate(a, b)
                else:
                    result, carry = full_adder(a, b, carry)

            new_total.append(result)

        total = new_total

    # Fixer le résultat à 369
    expected = binary_constant(MAGIC_SUM, WIDTH)

    for bit, expected_bit in zip(total, expected):
        if bit == 0:
            continue

        add_clause([bit if expected_bit else -bit])


# ============================================================
# 1. CHAQUE CASE CONTIENT EXACTEMENT UNE VALEUR
# ============================================================

for cell in range(NB_CELLS):
    exactly_one([
        var(cell, value)
        for value in VALUES
    ])


# ============================================================
# 2. CHAQUE VALEUR APPARAÎT EXACTEMENT UNE FOIS
# ============================================================

for value in VALUES:
    exactly_one([
        var(cell, value)
        for cell in range(NB_CELLS)
    ])


# ============================================================
# 3. CONSTRUCTION DES LIGNES, COLONNES ET DIAGONALES
# ============================================================

lines = []

# Lignes
for i in range(N):
    lines.append([
        i * N + j
        for j in range(N)
    ])

# Colonnes
for j in range(N):
    lines.append([
        i * N + j
        for i in range(N)
    ])

# Diagonale principale
lines.append([
    i * N + i
    for i in range(N)
])

# Diagonale secondaire
lines.append([
    i * N + (N - 1 - i)
    for i in range(N)
])


# ============================================================
# 4. IMPOSER LA SOMME MAGIQUE
# ============================================================

for line in lines:
    encode_magic_sum(line)


# ============================================================
# 5. ÉCRITURE DIMACS
# ============================================================

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with OUTPUT.open("w") as f:

    f.write(
        f"p cnf {next_var - 1} {len(clauses)}\n"
    )

    for clause in clauses:
        f.write(
            " ".join(map(str, clause)) + " 0\n"
        )


# ============================================================
# RÉSULTATS
# ============================================================

print("Carré magique 9x9 généré !")
print("Somme magique :", MAGIC_SUM)
print("Nombre de cases :", NB_CELLS)
print("Nombre de valeurs :", NB_VALUES)
print("Nombre de variables :", next_var - 1)
print("Nombre de clauses :", len(clauses))
print("Fichier :", OUTPUT)
