# Instalación y mantenimiento

## Requisitos

HI Storage Monitor funciona en Linux con KDE Plasma 6. El instalador usa
KPackage y registra el motor en el bus D-Bus de la sesión. No requiere
compilación ni permisos de administrador para instalar el programa.

| Componente | Dependencias |
|---|---|
| Escritorio | Plasma 6, KPackage con kpackagetool6, Qt Quick, Kirigami, org.kde.plasma.workspace.dbus y UDisks2 |
| Motor y análisis | Python 3 con sqlite3, PyGObject, Gio, GLib y PySide6 con Qt Quick Widgets |
| Histórico | SQLite 3.35 o posterior con funciones JSON |
| Conexiones remotas | libsecret, libsoup 3, glib-networking y Secret Service con cartera predeterminada |

El servicio usa `/usr/bin/python`. Comprueba que ese intérprete puede importar
los módulos del sistema. Los nombres de los paquetes varían según la distribución.
Para comprobar las dependencias básicas sin instalar nada, ejecuta

```sh
command -v kpackagetool6
/usr/bin/python -B -c 'import sqlite3, gi; from gi.repository import Gio, GLib; from PySide6 import QtQuickWidgets'
```

## Instalar

Desde la raíz del proyecto, en una sesión de Plasma y sin sudo, ejecuta

```sh
python -B tools/manage.py install --native
python -B tools/verify_install.py
```

Añade **HI Storage Monitor** desde el selector de elementos gráficos.
El verificador comprueba el catálogo de Plasma, carga el panel sin colocarlo
en el escritorio y consulta el motor. Puede iniciar el servicio de usuario.

## Actualizar

Conserva la instancia del widget en su sitio. Espera a que termine cualquier
operación de guardado y utiliza la nueva distribución desde su raíz.

```sh
python -B tools/manage.py update --native
```

El instalador actualiza el mismo identificador de paquete. Si Plasma o el
motor conservan código anterior en memoria, espera al siguiente inicio
normal de sesión. Comprueba la interfaz en **Preferencias → Acerca de**
y el motor con `python -B tools/verify_install.py`.

## Datos y recuperación

Las rutas son relativas a los directorios XDG de cada usuario.

| Directorio predeterminado | Contenido |
|---|---|
| `~/.local/share/hi-storage-monitor/` | Motor y lanzador |
| `~/.local/share/plasma/plasmoids/es.huelvainformatica.storagemonitor/` | Widget y recursos |
| `~/.local/share/dbus-1/services/` | Activación de es.huelvainformatica.StorageMonitor |
| `~/.config/hi-storage-monitor/` | Preferencias locales y catálogo de conexiones |
| `~/.local/state/hi-storage-monitor/` | Histórico SQLite, ajustes y estado de alertas |

Mantén la configuración y el histórico en almacenamiento privado local.
La cartera gestiona las credenciales por separado. Para recuperar una
versión anterior, conserva una copia compatible del programa, del directorio
del widget y de su archivo de activación. Restaura únicamente esos tres
componentes del mismo perfil cuando estén inactivos. No sustituyas la
configuración, la cartera ni la base de datos. Consulta las
[precauciones de respaldo de SQLite](historico.md).

Si el servicio no aparece después de instalar, actualiza el catálogo de la sesión.

```sh
busctl --user call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig
python -B tools/verify_install.py
```

## Desinstalar

Retira el widget del escritorio y cierra sus ventanas. La desinstalación
normal conserva preferencias, histórico y cartera.

```sh
python -B tools/manage.py uninstall
```

Si también quieres borrar el catálogo y las preferencias, elimina primero
las cuentas desde **Almacenamientos → Editar → Eliminar** y ejecuta
`python -B tools/manage.py uninstall --purge` en lugar de la retirada normal.
La purga se cancela si quedan cuentas. Para borrar el histórico de una
unidad usa **Histórico** antes de retirar la cuenta o desinstalar.

## Verificación en un entorno temporal

Las pruebas de integración usan Xvfb, xauth, D-Bus y directorios XDG
temporales. El equipo aporta el inventario local. Las cuentas de prueba
son ficticias. La comprobación de ventanas también requiere xdotool.
Ajusta la ruta de qmllint a la instalación de Qt 6 de tu distribución.

```sh
python -B -m unittest discover -s tests -v
/usr/lib/qt6/bin/qmllint plasmoid/contents/ui/*.qml
tools/isolated.sh tools/installation-test.sh
tools/isolated.sh python -B tools/integration.py
tools/isolated.sh python -B tools/widget_test.py
tools/isolated.sh python -B -m tools.analysis_test
tools/isolated.sh tools/center-test.sh
```
