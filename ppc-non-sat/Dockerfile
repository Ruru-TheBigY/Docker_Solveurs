# Image officielle MiniZinc (inclut Gecode, Chuffed et OR-Tools CP-SAT) + Python pour le worker
FROM minizinc/minizinc:latest

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# L'image officielle a un ENTRYPOINT "minizinc" : on le retire pour pouvoir lancer python3
ENTRYPOINT []
