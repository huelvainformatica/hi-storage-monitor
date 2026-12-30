[Español](README.es.md) · [Huelva Informática](https://huelvainformatica.com/) · [Changelog](CHANGELOG.md)

# HI Storage Monitor

A native **KDE Plasma 6** widget for Linux that shows free space on local drives, Google Drive™ and Hetzner Storage Box. Click a storage card to see what changed over the past day, week or month and how long the remaining space might last.

<p align="center">
  <img src="docs/images/widget.png" width="31%" alt="Plasma widget with local drives, a locked USB drive and two cloud accounts">
  <img src="docs/images/analysis.png" width="65%" alt="Seven-day usage chart with a measurement gap, Drive trash usage and a capacity estimate">
</p>

*Version 0.5.0 · Spanish interface · Both screenshots use fictional data.*

## What it monitors

- **Local storage.** See mounted volumes and USB devices. Locked devices display their state without being unlocked.
- **Cloud quotas.** Connect multiple accounts and control the order, visibility and refresh interval of each connection. Local monitoring works without an account.
- **Capacity trends.** Switch between GB and percentage over 7, 30, 90 or 365 days. Inspect points, review Drive trash usage or export the selected history to CSV.
- **Desktop alerts.** Set occupancy, free-space and trash thresholds. Review connection losses and unusual growth. Snooze notifications or schedule quiet hours.

## Requirements

Tested with Plasma 6.8.4, Qt and PySide6 6.12.1, Python 3.14 and SQLite 3.54 on Linux. Other combinations have not been verified. This release uses the Plasma widget catalog's private QML interface for installation verification.

| Component | Required system packages or modules |
| --- | --- |
| Desktop | Plasma 6, KPackage (`kpackagetool6`), Qt Quick Controls, Qt SVG, Kirigami, `org.kde.plasma.workspace.dbus`, D-Bus and UDisks2 |
| Service and charts | `/usr/bin/python` with PyGObject, GLib/GIO, PySide6 including Qt Quick Widgets, and SQLite 3.35+ with JSON functions |
| Optional cloud accounts | libsecret, libsoup 3, glib-networking and an unlocked default Secret Service collection such as KWallet |

## Install

Run these commands as your desktop user. The installer writes to your XDG data directory. It does not install system packages.

```sh
git clone --branch v0.5.0 --depth 1 https://github.com/huelvainformatica/hi-storage-monitor.git
cd hi-storage-monitor
python -B tools/manage.py install --native
python -B tools/verify_install.py
```

Open **Add Widgets** in Plasma and drag **HI Storage Monitor** to your desktop. For an existing installation, run `python -B tools/manage.py update --native` from the newer source directory. Plasma may keep the previous view until your next login.

## Connect a provider

Select **Añadir almacenamiento** and choose a provider. Check the displayed quota before confirming storage in KWallet.

- **Hetzner Storage Box** — Create a dedicated **Read** API token in [Hetzner Console](https://console.hetzner.com/). Select the box in the assistant. The token can cover other resources within that project. The minimum automatic interval is ten minutes.
- **Google Drive** — Enable the Drive API in your own [Google Cloud project](https://console.cloud.google.com/). Configure consent and a desktop OAuth client. Enter the client ID and secret in the assistant, then authorize in your browser. The minimum automatic interval is five minutes. The restricted `drive.metadata.readonly` scope allows broader metadata access than the quota request uses. No shared or verified OAuth client is provided. Review [Google's verification rules](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification) before distributing a client.

## Privacy and limitations

The service reads quota information without scanning remote files, modifying backups or emptying trash. Account secrets are kept in the system wallet. Local processes in your session can access usage metrics over D-Bus. Keep credentials, account names and exported CSV files private.

History is stored in an **unencrypted** per-user SQLite database under `$XDG_STATE_HOME/hi-storage-monitor` (normally `~/.local/state/hi-storage-monitor`). The default retention period is 365 days. Measurements are normally recorded every 15 minutes while the service runs. Gaps remain visible. Google storage may be shared across services or an organization. Trash is already included in the global usage figure.

Forecasts need at least seven days of sufficient coverage. The model uses median daily readings and a robust trend estimate. A quota change, rotating backups or a sudden cleanup may delay a forecast. Treat dates as estimates. Check actual provider quotas before making capacity decisions.

## Uninstall

Remove the widget from Plasma, close its windows and run the following command from the source directory.

```sh
python -B tools/manage.py uninstall
```

Normal removal keeps settings, wallet entries and history. To remove an account or its local history, use the relevant controls before uninstalling.

## Credits and license

Created by [Huelva Informática](https://huelvainformatica.com/). Artistic and technical direction by Azul. Project lead Gonzalo. Development by Codex.

**Proprietary software.** See the [license](LICENSE), [dependency notices](DEPENDENCIES.md) and [artwork credits](plasmoid/contents/images/NOTICE.md).
