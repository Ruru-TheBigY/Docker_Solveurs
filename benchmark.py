
import subprocess
import time
import json
import re
import hashlib
import platform

from pathlib import Path
from datetime import datetime
import csv


# ==========================================
# CONFIGURATION
# ==========================================

IMAGE = "cadical-solver"

INSTANCE = Path("instances/carre_magique.cnf")

RESULTS_DIR = Path("resultats")

SOLVER_NAME = "cadical"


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

    if re.search(r"s SATISFIABLE", text):
        return "SAT"

    if re.search(r"s UNSATISFIABLE", text):
        return "UNSAT"

    if return_code == 10:
        return "SAT"

    if return_code == 20:
        return "UNSAT"

    return "UNKNOWN"


# ==========================================
# BENCHMARK
# ==========================================

def run_benchmark():

    if not INSTANCE.exists():
        raise FileNotFoundError(INSTANCE)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    output_dir = RESULTS_DIR / f"{SOLVER_NAME}_{timestamp}"

    output_dir.mkdir(parents=True, exist_ok=False)

    # Copie de l'instance pour conserver
    # exactement le problème utilisé.
    problem_copy = output_dir / "problem.cnf"

    problem_copy.write_bytes(INSTANCE.read_bytes())

    # Statistiques de l'instance
    cnf_info = parse_cnf(problem_copy)

    # Vérification de Docker
    subprocess.run(
        ["docker", "info"],
        check=True,
        capture_output=True,
        text=True
    )

    # Commande Docker
    docker_command = [
        "docker", "run",
        "--rm",
        "--memory=2g",
        "--cpus=2",
        "-v",
        f"{problem_copy.resolve()}:/data/problem.cnf:ro",
        "--entrypoint",
        "/usr/bin/time",
        IMAGE,
        "-v",
        "cadical",
        "/data/problem.cnf"
    ]

    print("Lancement de CaDiCaL...")

    start = time.perf_counter()

    process = subprocess.run(
        docker_command,
        capture_output=True,
        text=True
    )

    end = time.perf_counter()

    wall_time = end - start

    # Récupération des sorties
    stdout = process.stdout
    stderr = process.stderr

    (output_dir / "solver.log").write_text(
        stdout + "\n" + stderr,
        encoding="utf-8"
    )

    # Extraction des statistiques GNU Time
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
        r"Percent of CPU this job got:\s*(\d+)%?",
        stderr
    )

    # Détection du résultat
    status = detect_status(
        stdout + "\n" + stderr,
        process.returncode
    )

    # Récupération de la solution
    solution_lines = [
        line for line in stdout.splitlines()
        if line.startswith("v ")
    ]

    (output_dir / "solution.txt").write_text(
        "\n".join(solution_lines),
        encoding="utf-8"
    )

    # Métadonnées
    metrics = {

        "solver": SOLVER_NAME,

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

            "docker_image": IMAGE,

            "os": platform.platform(),

            "python_version": platform.python_version(),

            "memory_limit": "2g",

            "cpu_limit": 2
        }
    }

    with open(output_dir / "metrics.json", "w") as f:

        json.dump(metrics, f, indent=4)
        update_comparison(metrics)

    print("\n========== RÉSULTATS ==========")

    print("Statut :", status)

    print("Wall time :", wall_time, "secondes")

    print("CPU time :", cpu_time, "secondes")

    print("CPU usage :", cpu_percent, "%")

    print("Peak RAM :", peak_ram, "MiB")

    print("Variables :", cnf_info["variables"])

    print("Clauses :", cnf_info["clauses"])

    print("Dossier :", output_dir)


def update_comparison(metrics):

    csv_path = RESULTS_DIR / "comparaison.csv"

    fields = [
        "timestamp",
        "solver",
        "status",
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


if __name__ == "__main__":
    run_benchmark()
    
