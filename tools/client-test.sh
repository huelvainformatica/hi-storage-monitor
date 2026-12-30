#!/bin/bash
set -eu
test -f "$HOME/.hi-private-test"
python -B -m hi_storage.service &
engine=$!
sleep .6
export QT_FORCE_STDERR_LOGGING=1
/usr/lib/qt6/bin/qml tools/ClientTest.qml > "$HOME/client-test" 2>&1 &
client=$!
for i in {1..50}; do
    if grep -q 'HI SIGNAL' "$HOME/client-test"; then break; fi
    sleep .1
done
kill "$engine"
wait "$client" || { head "$HOME/client-test"; exit 1; }
grep 'HI ' "$HOME/client-test"
grep -q 'HI RECONNECTED' "$HOME/client-test"
