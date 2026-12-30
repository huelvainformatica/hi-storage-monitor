#!/bin/bash
set -eu
test -f "$HOME/.hi-private-test" && [[ "$DISPLAY" == :* ]] || exit 1
svc=es.huelvainformatica.StorageMonitor
open_center() {
    busctl --user call "$svc" /es/huelvainformatica/StorageMonitor "$svc" Analyze s ""
}
open_center
sleep 3
win=$(xdotool search --onlyvisible --name 'HI Storage Monitor · Monitorización')
open_center
sleep 2
test "$win" = "$(xdotool search --onlyvisible --name 'HI Storage Monitor · Monitorización')"
test -s "$XDG_STATE_HOME/hi-storage-monitor/history.sqlite3"
echo "OK apertura y reutilización del centro por D-Bus"
