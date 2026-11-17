
# Image de base légère
FROM debian:bookworm-slim

# Installation des dépendances
RUN apt-get update && apt-get install -y \
    git \
    make \
    g++ \
    ca-certificates \
    time \
    && rm -rf /var/lib/apt/lists/*

# Récupération du code source de CaDiCaL
WORKDIR /opt
RUN git clone https://github.com/arminbiere/cadical.git

# Compilation de CaDiCaL
WORKDIR /opt/cadical
RUN ./configure && make -j$(nproc)

# Ajout du solveur au PATH
ENV PATH="/opt/cadical/build:${PATH}"

# Dossier de travail pour les instances SAT
WORKDIR /data

# Commande par défaut
ENTRYPOINT ["cadical"]
