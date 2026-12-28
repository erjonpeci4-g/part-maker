# Everything that touches model-written code runs in here: CadQuery, OpenSCAD, Gmsh, CalculiX.
# Debian 12, because Debian 13 has no CalculiX package. The two halves download side by side.
FROM python:3.12-slim-bookworm AS packages
COPY docker/requirements.txt /req.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --prefix=/packages -r /req.txt

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends \
      openscad calculix-ccx libgl1 libglu1-mesa libxrender1 libxcursor1 libxft2 libxinerama1 libxi6 libgomp1 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=packages /packages /usr/local
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
RUN useradd -m maker
USER maker
WORKDIR /work
