#!/usr/bin/env bash
# Run from the repository root. Use a fresh, private directory for both arguments.
set -euo pipefail
root=${1:?extracted ORAND-CAR-2014 directory}
dest=${2:?new private output directory}
umask 077
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=3
mkdir "$dest"
mkdir "$dest/models" "$dest/logs"
python -m credit29.data "$root" "$dest/models" > "$dest/logs/split.json"
cmp records/29/split.json "$dest/logs/split.json"
train() {
    local name=$1
    shift
    python -m credit29.train "$root" "$dest/models" "$name" "$@" > "$dest/logs/$name.jsonl"
}
train raw --mode original
train paper
train rawaug --mode original --augment --threads 2
train aug --augment
train scratch --augment --scratch --threads 2
train res --augment --arch res --lr .002 --epochs 22
python -m credit29.evaluate "$root" "$dest/models" "$dest/logs" develop
python -m credit29.cross "$root" "$dest/models" "$dest/logs"
python -m credit29.evaluate "$root" "$dest/models" "$dest/logs" freeze
python -m credit29.evaluate "$root" "$dest/models" "$dest/logs" lock
python -m credit29.evaluate "$root" "$dest/models" "$dest/logs" test
