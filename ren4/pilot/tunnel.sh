#!/bin/sh
# usage: tunnel.sh LOCAL_PORT HOST SSH_PORT   keeps a tunnel to the pod's server (port 8000) open, reconnecting
while true; do
  ssh -N -L "$1":127.0.0.1:8000 -p "$3" -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=20 -o ServerAliveCountMax=3 -o ExitOnForwardFailure=yes root@"$2"
  sleep 5
done
