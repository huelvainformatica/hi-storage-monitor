[English](README.md) · [Huelva Informática](https://huelvainformatica.com/) · [Historial de cambios](CHANGELOG.md)

# HI Storage Monitor

Widget nativo de **KDE Plasma 6** para Linux. Consulta el espacio libre de tus discos locales, Google Drive™ y Hetzner Storage Box. Pulsa una tarjeta para ver cuánto ha cambiado el consumo en un día, una semana o un mes y cuándo podrías agotar el espacio disponible.

<p align="center">
  <img src="docs/images/widget.png" width="31%" alt="Widget con discos locales, una unidad USB bloqueada y dos cuentas remotas">
  <img src="docs/images/analysis.png" width="65%" alt="Gráfica semanal con un intervalo sin datos, uso de la papelera y estimación de agotamiento">
</p>

*Versión 0.5.0 · Interfaz en español · Ambas capturas utilizan datos ficticios.*

## Funciones

- **Almacenamiento local.** Consulta volúmenes montados y dispositivos USB. Las unidades bloqueadas muestran su estado sin que el monitor las desbloquee.
- **Cuotas remotas.** Conecta varias cuentas y configura el orden, la visibilidad y el intervalo de cada conexión. Puedes usar el widget solo con discos locales.
- **Evolución.** Alterna entre GB y porcentaje en periodos de 7, 30, 90 o 365 días. Consulta cada punto, revisa la papelera de Drive o exporta el histórico a CSV.
- **Avisos de escritorio.** Configura límites de ocupación, espacio libre y papelera. Consulta pérdidas de conexión y aumentos inusuales. Puedes posponer los avisos o programar horas de silencio.

## Requisitos

Probado en Linux con Plasma 6.8.4, Qt y PySide6 6.12.1, Python 3.14 y SQLite 3.54. No se han verificado otras combinaciones. El verificador de instalación utiliza una interfaz QML privada del catálogo de Plasma.

| Componente | Paquetes o módulos del sistema |
| --- | --- |
| Escritorio | Plasma 6, KPackage (`kpackagetool6`), Qt Quick Controls, Qt SVG, Kirigami, `org.kde.plasma.workspace.dbus`, D-Bus y UDisks2 |
| Motor y gráficas | `/usr/bin/python` con PyGObject, GLib/GIO, PySide6 con Qt Quick Widgets y SQLite 3.35 o posterior con funciones JSON |
| Cuentas opcionales | libsecret, libsoup 3, glib-networking y una cartera predeterminada de Secret Service desbloqueada, como KWallet |

## Instalación

Ejecuta estos comandos desde tu sesión de escritorio, sin sudo. El instalador utiliza tu directorio de datos XDG. Las dependencias deben estar instaladas previamente.

```sh
git clone --branch v0.5.0 --depth 1 https://github.com/huelvainformatica/hi-storage-monitor.git
cd hi-storage-monitor
python -B tools/manage.py install --native
python -B tools/verify_install.py
```

Abre **Añadir elementos gráficos** en Plasma y arrastra **HI Storage Monitor** al escritorio. Para actualizar una instalación existente, ejecuta `python -B tools/manage.py update --native` desde la nueva versión. Plasma puede mantener la vista anterior hasta el siguiente inicio de sesión.

## Conexiones

Pulsa **Añadir almacenamiento**, selecciona el proveedor y comprueba la cuota antes de confirmar el guardado en KWallet.

- **Hetzner Storage Box.** Crea un token exclusivo de lectura en [Hetzner Console](https://console.hetzner.com/) y selecciona la caja. El permiso puede abarcar otros recursos del proyecto. El intervalo automático mínimo es de diez minutos.
- **Google Drive.** Activa la API de Drive en tu [proyecto de Google Cloud](https://console.cloud.google.com/). Configura el consentimiento y crea un cliente OAuth de escritorio. Introduce el ID y el secreto en el asistente y autoriza el acceso en el navegador. El intervalo mínimo es de cinco minutos. El permiso restringido `drive.metadata.readonly` permite consultar más metadatos de los que requiere la cuota. No se incluye un cliente OAuth público verificado. Revisa los [requisitos de Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification) antes de distribuir un cliente.

## Privacidad y limitaciones

El motor consulta cuotas sin recorrer archivos remotos, modificar copias ni vaciar la papelera. Las credenciales se guardan en la cartera del sistema. Los procesos de tu sesión pueden consultar métricas por D-Bus. Protege las credenciales, los alias y los CSV exportados.

El histórico se guarda en una base SQLite local **sin cifrar** en `$XDG_STATE_HOME/hi-storage-monitor`, normalmente `~/.local/state/hi-storage-monitor`. La retención inicial es de 365 días. El motor registra normalmente una lectura cada 15 minutos mientras está activo y deja visibles los periodos sin datos. Google puede compartir la cuota entre servicios o con una organización. La papelera ya está incluida en el uso global.

Las predicciones requieren un mínimo de siete días con cobertura suficiente. Se calculan con medianas diarias y una estimación robusta de la tendencia. Una ampliación de cuota, una rotación de copias o una limpieza importante pueden retrasar la estimación. Las fechas son orientativas.

## Desinstalación

Retira el widget del escritorio, cierra sus ventanas y ejecuta desde el directorio del proyecto

```sh
python -B tools/manage.py uninstall
```

La retirada normal conserva preferencias, cartera e histórico. Si deseas borrar una cuenta o sus mediciones, utiliza los controles correspondientes antes de desinstalar.

## Documentación

[Instalación y mantenimiento](docs/operacion.md) · [Proveedores](docs/proveedores.md) · [Alertas y preferencias](docs/monitorizacion.md) · [Histórico y predicciones](docs/historico.md)

## Créditos y licencia

Creado por [Huelva Informática](https://huelvainformatica.com/). Dirección artística y técnica de Azul. Responsable del proyecto Gonzalo. Desarrollo de Codex.

**Software propietario.** Consulta la [licencia](LICENSE), las [dependencias](DEPENDENCIES.md) y las [atribuciones gráficas](plasmoid/contents/images/NOTICE.md).
