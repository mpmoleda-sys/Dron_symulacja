#!/usr/bin/env bash
# Zatrzymuje nagrywanie (SIGINT -> domkniecie plikow) i ruch celu.
N=${1:-run1}
docker exec knr_drone bash -c "
tmux send-keys -t cr C-c 2>/dev/null; tmux send-keys -t mv C-c 2>/dev/null
for i in \$(seq 1 20); do grep -q zamkniete /root/logs/chase/${N}_cr.log && break; sleep 1; done
tail -n 2 /root/logs/chase/${N}_cr.log; tail -n 2 /root/logs/chase/${N}_mv.log
ls -la /root/logs/chase/ | grep ${N}_
"
