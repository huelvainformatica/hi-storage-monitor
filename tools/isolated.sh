#!/bin/bash
set -eu
umask 077
cd "$(dirname "$0")/.."
base=$(mktemp -d /tmp/hi-storage.XXXXXXXX)
trap 'rm -rf -- "$base"' EXIT
trap 'exit 1' INT TERM
export HOME=$base XDG_RUNTIME_DIR=$base/run XDG_DATA_HOME=$base/data XDG_CONFIG_HOME=$base/config
touch "$base/.hi-private-test"
export XDG_CACHE_HOME=$base/cache XDG_STATE_HOME=$base/state
mkdir -m 700 "$XDG_RUNTIME_DIR"
unset WAYLAND_DISPLAY DISPLAY DBUS_SESSION_BUS_ADDRESS SESSION_MANAGER
export QT_QPA_PLATFORM=xcb QT_QUICK_BACKEND=software XDG_SESSION_TYPE=x11
export QT_NO_GLIB=0 GTK_USE_PORTAL=0 QT_QPA_PLATFORMTHEME=generic
python -B tools/manage.py install --native
# Limitar la activación del bus privado al motor de esta prueba.
cat > "$base/bus.conf" <<EOF
<busconfig>
  <type>session</type>
  <listen>unix:tmpdir=$base</listen>
  <auth>EXTERNAL</auth>
  <servicedir>$XDG_DATA_HOME/dbus-1/services</servicedir>
  <policy context="default">
    <allow own="*"/>
    <allow send_destination="*"/>
    <allow receive_sender="*"/>
  </policy>
</busconfig>
EOF
xvfb-run -a -s '-screen 0 1920x1600x24 -nolisten tcp' dbus-run-session --config-file="$base/bus.conf" -- "$@"
