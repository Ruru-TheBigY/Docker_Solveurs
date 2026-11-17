
import subprocess
import time
import json
import re
import hashlib
import platform
import csv
import shutil

from pathlib import Path
from datetime import datetime


# ============================================================
# CONFIGURATION
# ============================================================

INSTANCE = Path("instances/carre_magique_9.cnf")

RESULTS_DIR = Path("resultats")

MEMORY_LIMIT = "2g"
CPU_LIMIT = "2"

TIMEOUT = 3600  # 1 heure maximum par solveur

SOLVERS = {
    "cadical": {
        "image": "cadical-solver",
        "executable": "cadical",
        "format": "cnf"
    },

    "march": {
        "image": "march:latest",
        "executable": "march_nh",
        "format": "cnf"
    },

    "depqbf": {
        "image": "depqbf-solver",
        "executable": "depqbf",
        "format": "qdimacs"
    }
}


# ============================================================
# UTILITAIRES
# ============================================================

def sha256_file(path):
    """Calcule le hash SHA256 d'un fichier."""

    sha256 = hashlib.sha256()

    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def parse_cnf(path):
    """Récupère le nombre de variables et de clauses."""

    with open(path, "r") as f:

        for line in f:

            if line.startswith("p cnf"):

                parts = line.split()

                return {
                    "variables": int(parts[2]),
                    "clauses": int(parts[3])
                }

    raise ValueError("En-tête DIMACS 'p cnf' introuvable.")


# ============================================================
# CONVERSION CNF -> QDIMACS
# ============================================================

def convert_to_qdimacs(cnf_path, qdimacs_path):
    """
    Convertit une formule SAT DIMACS CNF en QDIMACS.

    Toutes les variables sont quantifiées existentiellement.
    La formule obtenue est donc logiquement équivalente
    à la formule SAT initiale.
    """

    info = parse_cnf(cnf_path)
    n_variables = info["variables"]

    with open(cnf_path, "r") as src:
        lines = src.readlines()

    with open(qdimacs_path, "w") as dst:

        prefix_written = False

        for line in lines:

            dst.write(line)

            if line.startswith("p cnf") and not prefix_written:

                variables = " ".join(
                    str(i) for i in range(1, n_variables + 1)
                )

                dst.write(f"e {variables} 0\n")

                prefix_written = True

    if not prefix_written:
        raise ValueError("Impossible de convertir : en-tête CNF absent.")

    print(f"[INFO] QDIMACS créé : {qdimacs_path}")


# ============================================================
# EXTRACTION DES RESULTATS
# ============================================================

def detect_status(text, return_code):
    """
    Détecte le résultat du solveur.

    Les tests UNSAT sont effectués avant SAT pour éviter
    les erreurs de détection dues au mot SATISFIABLE.
    """

    upper = text.upper()

    # Formats de sortie textuels classiques
    if re.search(r"\bUNSATISFIABLE\b", upper):
        return "UNSAT"

    if re.search(r"\bSATISFIABLE\b", upper):
        return "SAT"

    # Format de sortie QDIMACS : s cnf 1 / s cnf 0
    if re.search(r"^\s*s\s+cnf\s+0\s*$", text, re.MULTILINE | re.IGNORECASE):
        return "UNSAT"

    if re.search(r"^\s*s\s+cnf\s+1\s*$", text, re.MULTILINE | re.IGNORECASE):
        return "SAT"

    # Codes de retour standards SAT
    if return_code == 10:
        return "SAT"

    if return_code == 20:
        return "UNSAT"

    if return_code == 124:
        return "TIMEOUT"

    return "UNKNOWN"


def extract_time(pattern, text):
    match = re.search(pattern, text)

    if match:
        try:
            return float(match.group(1))
        except ValueError:
            pass

    return None


def extract_memory(text):
    """Extrait la mémoire maximale utilisée en MiB."""

    match = re.search(
        r"Maximum resident set size \(kbytes\):\s*(\d+)",
        text
    )

    if match:
        return round(int(match.group(1)) / 1024, 2)

    return None


def extract_metrics(text):
    """Récupère les métriques fournies par GNU time."""

    return {
        "cpu_user": extract_time(
            r"User time \(seconds\):\s*([\d.]+)", text
        ),

        "cpu_system": extract_time(
            r"System time \(seconds\):\s*([\d.]+)", text
        ),

        "cpu_percent": extract_time(
            r"Percent of CPU this job got:\s*([\d.]+)", text
        ),

        "peak_ram_mib": extract_memory(text)
    }


# ============================================================
# EXECUTION D'UN SOLVEUR
# ============================================================

def run_solver(solver_name, config, instance_path, output_dir):

    print(f"\n{'=' * 60}")
    print(f" SOLVEUR : {solver_name.upper()}")
    print(f"{'=' * 60}")

    # Préparation du dossier
    solver_dir = output_dir / solver_name
    solver_dir.mkdir(parents=True, exist_ok=True)

    # Copie de l'instance dans le dossier du solveur
    local_instance = solver_dir / instance_path.name

    shutil.copy2(instance_path, local_instance)

    # Informations sur l'instance
    instance_info = parse_cnf(INSTANCE)

    # Construction de la commande Docker
    docker_command = [
        "docker",
        "run",
        "--rm",
        f"--memory={MEMORY_LIMIT}",
        f"--cpus={CPU_LIMIT}",
        "-v",
        f"{local_instance.resolve()}:/data/problem:{'ro'}",
        "--entrypoint",
        "/usr/bin/time",
        config["image"],
        "-v",
        config["executable"],
        "/data/problem"
    ]

    print("[INFO] Commande :", " ".join(docker_command))

    start = time.perf_counter()

    try:

        process = subprocess.run(
            docker_command,
            capture_output=True,
            text=True,
            timeout=TIMEOUT
        )

        wall_time = time.perf_counter() - start

        stdout = process.stdout or ""
        stderr = process.stderr or ""

        full_output = stdout + "\n" + stderr

        return_code = process.returncode

        status = detect_status(full_output, return_code)

    except subprocess.TimeoutExpired as e:

        wall_time = time.perf_counter() - start

        stdout = e.stdout or ""
        stderr = e.stderr or ""

        if isinstance(stdout, bytes):
            stdout = stdout.decode(errors="replace")

        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")

        full_output = stdout + "\n" + stderr

        return_code = None
        status = "TIMEOUT"

    except Exception as e:

        wall_time = time.perf_counter() - start

        full_output = str(e)

        return_code = None
        status = "ERROR"

    # Extraction des métriques
    metrics = extract_metrics(full_output)

    cpu_user = metrics["cpu_user"]
    cpu_system = metrics["cpu_system"]

    cpu_total = (
        cpu_user + cpu_system
        if cpu_user is not None and cpu_system is not None
        else None
    )

    # Résultats
    result = {

        "timestamp": datetime.now().isoformat(),

        "solver": solver_name,

        "image": config["image"],

        "format": config["format"],

        "status": status,

        "return_code": return_code,

        "wall_time_seconds": round(wall_time, 4),

        "cpu_user_seconds": cpu_user,

        "cpu_system_seconds": cpu_system,

        "cpu_total_seconds": cpu_total,

        "cpu_percent": metrics["cpu_percent"],

        "peak_ram_mib": metrics["peak_ram_mib"],

        "variables": instance_info["variables"],

        "clauses": instance_info["clauses"],

        "instance_sha256": sha256_file(INSTANCE),

        "solver_instance_sha256": sha256_file(local_instance),

        "timeout_seconds": TIMEOUT,

        "memory_limit": MEMORY_LIMIT,

        "cpu_limit": CPU_LIMIT,

        "platform": platform.platform(),

        "python_version": platform.python_version()
    }

    # Sauvegarde des logs
    with open(solver_dir / "solver.log", "w", encoding="utf-8") as f:
        f.write(full_output)

    # Sauvegarde du JSON
    with open(solver_dir / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=4)

    print("\n[RESULTAT]")
    print(f"Statut       : {status}")
    print(f"Temps réel   : {wall_time:.4f} s")
    print(f"CPU          : {cpu_total} s")
    print(f"RAM maximale : {metrics['peak_ram_mib']} MiB")

    return result


# ============================================================
# COMPARAISON CSV
# ============================================================

def update_comparison(results):

    RESULTS_DIR.mkdir(exist_ok=True)

    csv_path = RESULTS_DIR / "comparaison.csv"

    fields = [
        "timestamp",
        "solver",
        "format",
        "status",
        "wall_time_seconds",
        "cpu_user_seconds",
        "cpu_system_seconds",
        "cpu_total_seconds",
        "cpu_percent",
        "peak_ram_mib",
        "variables",
        "clauses",
        "instance_sha256",
        "solver_instance_sha256"
    ]

    file_exists = csv_path.exists()

    with open(csv_path, "a", newline="", encoding="utf-8") as f:

        writer = csv.DictWriter(
            f,
            fieldnames=fields,
            extrasaction="ignore"
        )

        if not file_exists:
            writer.writeheader()

        for result in results:
            writer.writerow(result)

    print(f"\n[INFO] Comparaison enregistrée : {csv_path}")


# ============================================================
# BENCHMARK PRINCIPAL
# ============================================================

def run_benchmark():

    if not INSTANCE.exists():
        raise FileNotFoundError(f"Instance introuvable : {INSTANCE}")

    RESULTS_DIR.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_dir = RESULTS_DIR / f"benchmark_{timestamp}"

    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n==========================================")
    print(" BENCHMARK MULTI-SOLVEURS SAT / QBF")
    print("==========================================")

    # Vérification Docker
    subprocess.run(
        ["docker", "info"],
        check=True,
        stdout=subprocess.DEVNULL
    )

    # Conversion pour DepQBF
    qdimacs_path = output_dir / "carre_magique.qdimacs"

    convert_to_qdimacs(INSTANCE, qdimacs_path)

    # Exécution des solveurs
    results = []

    for solver_name, config in SOLVERS.items():

        if config["format"] == "qdimacs":
            solver_instance = qdimacs_path
        else:
            solver_instance = INSTANCE

        result = run_solver(
            solver_name,
            config,
            solver_instance,
            output_dir
        )

        results.append(result)

    # Sauvegarde de la comparaison
    update_comparison(results)

    # Résumé final
    print("\n==========================================")
    print(" RÉSUMÉ DU BENCHMARK")
    print("==========================================")

    for result in results:

        print(
            f"{result['solver']:10} | "
            f"{result['status']:8} | "
            f"{result['wall_time_seconds']:10.4f} s | "
            f"{result['peak_ram_mib']} MiB"
        )

    print("\nBenchmark terminé.")


if __name__ == "__main__":
    run_benchmark()
