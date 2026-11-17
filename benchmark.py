
import subprocess
import time
import json
import re
import hashlib
import platform
import csv

from pathlib import Path
from datetime import datetime


# ==========================================
# CONFIGURATION
# ==========================================

INSTANCE = Path("instances/carre_magique_9.cnf")

RESULTS_DIR = Path("resultats")

MEMORY_LIMIT = "2g"
CPU_LIMIT = 2

# Configuration des solveurs
SOLVERS = {
    "cadical": {
        "image": "cadical-solver",
        "executable": "cadical"
    },

    "march": {
        "image": "march:latest",
        "executable": "march_nh"
    }
}


# ==========================================
# OUTILS
# ==========================================

def sha256_file(path):

    h = hashlib.sha256()

    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)

    return h.hexdigest()


def parse_cnf(path):

    with open(path, "r") as f:

        for line in f:

            if line.startswith("p cnf"):

                _, _, variables, clauses = line.split()

                return {
                    "variables": int(variables),
                    "clauses": int(clauses)
                }

    raise ValueError("En-tête DIMACS introuvable")


def extract_time(pattern, text):

    match = re.search(pattern, text, re.MULTILINE)

    return float(match.group(1)) if match else None


def extract_memory(text):

    value = extract_time(
        r"Maximum resident set size \(kbytes\):\s*(\d+)",
        text
    )

    return value / 1024 if value is not None else None


def detect_status(text, return_code):

    # UNSAT doit être testé avant SAT
    if re.search(r"^\s*s\s+UNSATISFIABLE\b", text, re.MULTILINE):
        return "UNSAT"

    if re.search(r"^\s*s\s+SATISFIABLE\b", text, re.MULTILINE):
        return "SAT"

    # Codes de retour classiques des solveurs SAT
    if return_code == 10:
        return "SAT"

    if return_code == 20:
        return "UNSAT"

    return "UNKNOWN"


# ==========================================
# SAUVEGARDE CSV
# ==========================================

def update_comparison(metrics):

    csv_path = RESULTS_DIR / "comparaison.csv"

    fields = [
        "timestamp",
        "solver",
        "status",
        "exit_code",
        "wall_time_seconds",
        "cpu_time_seconds",
        "cpu_usage_percent",
        "peak_ram_mib",
        "variables",
        "clauses",
        "sha256"
    ]

    row = {
        "timestamp": metrics["timestamp"],
        "solver": metrics["solver"],
        "status": metrics["status"],
        "exit_code": metrics["exit_code"],

        "wall_time_seconds":
            metrics["performance"]["wall_time_seconds"],

        "cpu_time_seconds":
            metrics["performance"]["cpu_time_seconds"],

        "cpu_usage_percent":
            metrics["performance"]["cpu_usage_percent"],

        "peak_ram_mib":
            metrics["performance"]["peak_ram_mib"],

        "variables": metrics["problem"]["variables"],
        "clauses": metrics["problem"]["clauses"],
        "sha256": metrics["problem"]["sha256"]
    }

    with open(csv_path, "a", newline="", encoding="utf-8") as f:

        writer = csv.DictWriter(f, fieldnames=fields)

        if f.tell() == 0:
            writer.writeheader()

        writer.writerow(row)


# ==========================================
# EXÉCUTION D'UN SOLVEUR
# ==========================================

def run_solver(solver_name, config, problem_copy, cnf_info):

    image = config["image"]
    executable = config["executable"]

    timestamp = datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S"
    )

    output_dir = RESULTS_DIR / f"{solver_name}_{timestamp}"

    output_dir.mkdir(parents=True, exist_ok=False)

    # ======================================
    # COMMANDE DOCKER
    # ======================================

    docker_command = [
        "docker", "run",
        "--rm",

        f"--memory={MEMORY_LIMIT}",
        f"--cpus={CPU_LIMIT}",

        "-v",
        f"{problem_copy.resolve()}:/data/problem.cnf:ro",

        "--entrypoint",
        "/usr/bin/time",

        image,

        "-v",
        executable,
        "/data/problem.cnf"
    ]

    print(f"\nLancement de {solver_name.upper()}...")
    print("Image :", image)

    # ======================================
    # EXÉCUTION
    # ======================================

    start = time.perf_counter()

    process = subprocess.run(
        docker_command,
        capture_output=True,
        text=True
    )

    end = time.perf_counter()

    wall_time = end - start

    stdout = process.stdout
    stderr = process.stderr

    # ======================================
    # SAUVEGARDE DES LOGS
    # ======================================

    (output_dir / "solver.log").write_text(
        "========== STDOUT ==========\n"
        + stdout
        + "\n========== STDERR ==========\n"
        + stderr,
        encoding="utf-8"
    )

    # ======================================
    # EXTRACTION DES STATISTIQUES
    # ======================================

    cpu_user = extract_time(
        r"User time \(seconds\):\s*([\d.]+)",
        stderr
    )

    cpu_system = extract_time(
        r"System time \(seconds\):\s*([\d.]+)",
        stderr
    )

    cpu_time = (
        cpu_user + cpu_system
        if cpu_user is not None and cpu_system is not None
        else None
    )

    peak_ram = extract_memory(stderr)

    cpu_percent = extract_time(
        r"Percent of CPU this job got:\s*([\d.]+)%",
        stderr
    )

    # ======================================
    # DÉTECTION DU RÉSULTAT
    # ======================================

    status = detect_status(
        stdout + "\n" + stderr,
        process.returncode
    )

    # ======================================
    # SAUVEGARDE DE LA SOLUTION
    # ======================================

    solution_lines = [
        line for line in stdout.splitlines()
        if line.startswith("v ")
    ]

    (output_dir / "solution.txt").write_text(
        "\n".join(solution_lines),
        encoding="utf-8"
    )

    # ======================================
    # MÉTADONNÉES
    # ======================================

    metrics = {

        "solver": solver_name,

        "timestamp": timestamp,

        "status": status,

        "exit_code": process.returncode,

        "performance": {

            "wall_time_seconds": wall_time,

            "cpu_time_seconds": cpu_time,

            "cpu_user_seconds": cpu_user,

            "cpu_system_seconds": cpu_system,

            "cpu_usage_percent": cpu_percent,

            "peak_ram_mib": peak_ram
        },

        "problem": {

            "filename": INSTANCE.name,

            "variables": cnf_info["variables"],

            "clauses": cnf_info["clauses"],

            "sha256": sha256_file(problem_copy)
        },

        "environment": {

            "docker_image": image,

            "executable": executable,

            "os": platform.platform(),

            "python_version": platform.python_version(),

            "memory_limit": MEMORY_LIMIT,

            "cpu_limit": CPU_LIMIT
        }
    }

    # ======================================
    # ÉCRITURE JSON ET CSV
    # ======================================

    with open(output_dir / "metrics.json", "w") as f:

        json.dump(metrics, f, indent=4)

    update_comparison(metrics)

    # ======================================
    # AFFICHAGE
    # ======================================

    print("\n========== RÉSULTATS :", solver_name.upper(), "==========")

    print("Statut :", status)

    print("Exit code :", process.returncode)

    print("Wall time :", wall_time, "secondes")

    print("CPU time :", cpu_time, "secondes")

    print("CPU usage :", cpu_percent, "%")

    print("Peak RAM :", peak_ram, "MiB")

    print("Variables :", cnf_info["variables"])

    print("Clauses :", cnf_info["clauses"])

    print("Dossier :", output_dir)

    return metrics


# ==========================================
# BENCHMARK GLOBAL
# ==========================================

def run_benchmark():

    # Vérification de l'instance
    if not INSTANCE.exists():
        raise FileNotFoundError(INSTANCE)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    # Vérification Docker
    subprocess.run(
        ["docker", "info"],
        check=True,
        capture_output=True,
        text=True
    )

    # Copie de l'instance
    timestamp = datetime.now().strftime(
        "%Y-%m-%d_%H-%M-%S"
    )

    problem_copy = RESULTS_DIR / f"problem_{timestamp}.cnf"

    problem_copy.write_bytes(INSTANCE.read_bytes())

    # Informations CNF
    cnf_info = parse_cnf(problem_copy)

    print("\n========== BENCHMARK GLOBAL ==========")

    print("Instance :", INSTANCE.name)

    print("Variables :", cnf_info["variables"])

    print("Clauses :", cnf_info["clauses"])

    print("SHA256 :", sha256_file(problem_copy))

    # Lancement des solveurs
    all_results = []

    for solver_name, config in SOLVERS.items():

        metrics = run_solver(
            solver_name,
            config,
            problem_copy,
            cnf_info
        )

        all_results.append(metrics)

    # ======================================
    # COMPARAISON FINALE
    # ======================================

    print("\n========== COMPARAISON FINALE ==========")

    for metrics in all_results:

        name = metrics["solver"]

        perf = metrics["performance"]

        print(f"\n{name.upper()}")

        print("Statut :", metrics["status"])

        print("Temps :", perf["wall_time_seconds"], "s")

        print("RAM :", perf["peak_ram_mib"], "MiB")

    print("\nRésultats enregistrés dans :", RESULTS_DIR)


# ==========================================
# MAIN
# ==========================================

if __name__ == "__main__":

    run_benchmark()