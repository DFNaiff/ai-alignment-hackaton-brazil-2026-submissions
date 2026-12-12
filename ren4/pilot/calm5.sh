#!/bin/sh
# usage: calm5.sh URL SEED   one calm Plain session at full length (opening, then the plain version)
PY=/home/dfnaiff/miniconda3/envs/icaperf/bin/python
cd /home/dfnaiff/User/Repos/esr-durability-docs
OP=$($PY -I interp/pilot/ren4.py opening --script S0 --seed "$2" --tag calm5 --pod-url "$1" | head -1)
echo "opening: $OP"
$PY -I interp/pilot/ren4.py run --opening "$OP" --version plain --pod-url "$1"
