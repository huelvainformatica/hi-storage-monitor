# Runtime dependencies and notices

HI Storage Monitor ships Python and QML source files and application
artwork. It uses separately installed system packages. This repository
does not bundle runtime libraries, operating system packages or a Google
OAuth client. The project's proprietary terms apply to its own materials.

| Component | Role | Licensing information |
| --- | --- | --- |
| [Python](https://docs.python.org/3/license.html) | Session service and analysis | PSF License and component notices |
| [SQLite](https://www.sqlite.org/copyright.html) | History | Public domain |
| [Qt and PySide6](https://doc.qt.io/qtforpython-6/licenses.html) | Qt Quick, Widgets, Quick Widgets and Qt SVG | LGPLv3, GPL or commercial terms depending on module and distribution |
| KDE Plasma, Kirigami, KPackage and KWallet | Desktop integration | KDE system libraries under LGPL terms, component-specific notices apply |
| GLib, GIO, PyGObject, libsoup, glib-networking and libsecret | D-Bus, HTTPS and Secret Service | LGPL family, see individual packages |
| D-Bus and UDisks2 | Session and hardware events | External services under their own package terms |

System libraries can be replaced independently. Refer to your distribution's
package notices for the exact versions and licenses. Anyone packaging
the runtime must separately review all applicable terms, including
[Qt's licensing obligations](https://www.qt.io/development/open-source-lgpl-obligations).
Nothing in the project license limits rights granted under those terms.

See [artwork and trademarks](plasmoid/contents/images/NOTICE.md).
The [Drive API scope](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
used by this version is restricted. Operators distributing OAuth clients
must check [Google's verification requirements](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification).
