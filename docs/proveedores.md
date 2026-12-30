# Configuración de almacenamientos remotos

Abre **+ Añadir almacenamiento** desde el widget. Elige un nombre que no
contenga información secreta. El orden numérico menor aparece antes.
El intervalo se expresa en minutos. Ocultar conserva las actualizaciones.
Desactivar detiene la consulta. Cada alta crea una conexión independiente.
Puedes comprobar la cuota antes de confirmar. Cancelar descarta los datos
del asistente sin escribir una entrada nueva en KWallet.

## Hetzner Storage Box

1. En [Hetzner Console](https://console.hetzner.com/) selecciona el proyecto
   que contiene la Storage Box. Abre **Security → API Tokens → Generate API token**.
   Pon un nombre exclusivo y elige **Read**. Esta autorización está ligada al
   proyecto y puede cubrir más recursos que la caja elegida. No uses las
   claves de SFTP, el token de otro programa ni el permiso Read & Write.
   [Instrucciones de Hetzner](https://docs.hetzner.com/cloud/api/getting-started/generating-api-token/).
2. Selecciona **Hetzner Storage Box**, escribe el alias e introduce el token en
   el campo enmascarado. Pulsa **Buscar Storage Boxes**. Si solo existe una,
   se consulta automáticamente. Con varias, selecciona la que corresponda.
3. Comprueba total, usado, disponible y porcentaje contra la misma caja en
   Console. Pulsa **Confirmar y guardar en KWallet**. El intervalo mínimo
   automático es de diez minutos. Una actualización manual puede repetir cifras.

El conector usa [Hetzner API](https://docs.hetzner.cloud/reference/hetzner#tag/storage-boxes),
GET a https://api.hetzner.com/v1/storage_boxes y al recurso /{id}.
El total usa storage_box_type.size en bytes y el ocupado stats.size. No se
vuelven a sumar los snapshots. Disponible es el total menos el ocupado,
con mínimo cero. Se descartan valores incompletos y el estado initializing.
[Tipo de caja y unidades](https://github.com/hetznercloud/terraform-provider-hcloud/blob/main/docs/data-sources/storage_box_type.md)
y [cambios de estadísticas](https://docs.hetzner.cloud/changelog).

Si no aparece ninguna caja, comprueba el proyecto y que el producto esté en
Console. Una subcuenta de archivos, una cuenta Robot antigua o Storage Share
no equivalen a una credencial de proyecto. Para accesos exclusivamente SFTP,
[Hetzner documenta df por SFTP](https://docs.hetzner.com/storage/storage-box/available-disk-space/).
Esta versión no usa SSH, SFTP ni rclone.
Hetzner indica que su consola actualiza las cifras aproximadamente cada diez
minutos. La hora mostrada corresponde a la última consulta correcta. La API
puede devolver estadísticas generadas con anterioridad.

## Google Drive

### Cliente OAuth de escritorio

1. En [Google Cloud Console](https://console.cloud.google.com/) selecciona o
   crea un proyecto dedicado. En **APIs y servicios → Biblioteca** habilita
   **Google Drive API**. El responsable debe revisar las condiciones aplicables.
2. En **Google Auth Platform → Branding** configura el nombre de la aplicación,
   correo de soporte y contacto de desarrollo. En **Audience** elige la audiencia
   adecuada. Para una prueba externa deja la publicación en **Testing** e
   incorpora las cuentas autorizadas en **Test users**. El uso interno requiere
   una organización compatible.
3. En **Data Access** añade únicamente
   `https://www.googleapis.com/auth/drive.metadata.readonly`.
   [Configuración del consentimiento](https://developers.google.com/workspace/guides/configure-oauth-consent).
4. En **Clients → Create client** elige **Desktop app** y guarda el cliente.
   Ten disponibles el ID y el secreto de cliente durante la creación. No
   descargues archivos de credenciales en el repositorio ni en ubicaciones
   sincronizadas. [Crear un cliente OAuth](https://developers.google.com/workspace/guides/create-credentials).
5. En el widget selecciona **Google Drive** e introduce el alias, el ID y
   el secreto del cliente. Pulsa **Autorizar con Google**. Elige la cuenta y
   completa el consentimiento en el navegador habitual. Nunca escribas la
   contraseña de Google en el monitor. Vuelve al asistente antes de tres
   minutos. Comprueba la cuota y pulsa **Confirmar y guardar en KWallet**.
6. Repite el alta para cada cuenta. El intervalo automático mínimo es cinco
   minutos. Si la prueba externa pierde autorización al cabo de siete días,
   vuelve a conectar. [Caducidad en modo Testing](https://developers.google.com/identity/protocols/oauth2).

El [flujo de escritorio](https://developers.google.com/identity/protocols/oauth2/native-app)
usa PKCE S256, state de un solo uso y retorno HTTP temporal a 127.0.0.1
en un puerto asignado por el sistema. El navegador recibe la petición de
autorización. La aplicación canjea el código directamente con Google por HTTPS.
La cancelación local no revoca un consentimiento ya concedido en Google.

### Interpretación

[about.get](https://developers.google.com/workspace/drive/api/reference/rest/v3/about/get)
solicita solo storageQuota. El total y el porcentaje corresponden a **todos
los servicios de Google**. En el modo ampliado aparecen Drive y la papelera
cuando se conocen. Son desgloses y no deben sumarse al uso global.
Sin el campo `limit` se indica que no hay límite definido. Cuando Workspace comparte
cuota, usage y limit pueden pertenecer a la organización. La respuesta
por sí sola no identifica con certeza ese régimen. Evita sumar varias
cuentas de la misma organización. [Campos oficiales de cuota](https://developers.google.com/workspace/drive/api/reference/rest/v3/about).

El permiso de metadatos de lectura abarca más información de la que
consulta el monitor. Esta distribución no incluye un cliente OAuth público.
Consulta los [alcances de Drive](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
y los [requisitos de verificación](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)
si vas a distribuir una aplicación con tu propio cliente.

## Credenciales y gestión de cuentas

**Almacenamientos** se abre desde el botón de nube o desde el engranaje.
Actualiza o cancela una consulta individual en la lista. En **Editar** puedes
renombrar, cambiar el orden y el intervalo, ocultar o desactivar. Pulsa
**Guardar preferencias**. La opción **Probar conexión** comprueba los datos
guardados. Para cambiar el acceso, rellena los campos nuevos, prueba y confirma.
Tras cerrar sesión vuelve a autorizar para reactivar la cuenta.

- **Cerrar sesión** borra la entrada propia de la cartera y deja el perfil
  desactivado. **Eliminar** borra además el perfil local. Ninguna acción borra
  datos remotos. Para revocar el permiso en origen, utiliza la administración
  del token de Hetzner o las [conexiones de Google](https://myaccount.google.com/connections).
  Comprueba si otras cuentas utilizan el mismo cliente o token antes de revocar.
- Las entradas se identifican con claves aleatorias por conexión y el esquema
  es.huelvainformatica.StorageMonitor. Libsecret usa la colección predeterminada
  de Secret Service. En KDE verifica que KWallet gestiona ese servicio, que
  existe una cartera predeterminada y que se puede desbloquear. Se rechazan
  sesiones de transporte sin cifrado. Si falla, abre KWalletManager, desbloquea
  la cartera y reintenta desde el gestor. Los discos locales siguen disponibles.
- El token de Hetzner y la selección de caja, o los datos OAuth de escritorio,
  tokens y caducidad, se guardan en la cartera. Antes de confirmar solo existen
  en memoria de la aplicación. Python y Qt no garantizan borrado físico inmediato
  de la RAM. No usar secretos en alias. No compartir el portapapeles, capturas
  del navegador ni salidas del inventario. No hay exportación de claves.
- El catálogo XDG contiene solo claves opacas, proveedor, alias, orden, intervalo,
  indicadores de estado y generación de acceso. Las cuotas se conservan también en el [histórico local](historico.md). La cartera y el archivo de preferencias no forman una
  transacción conjunta. Tras un corte durante el guardado, comprueba el perfil
  y vuelve a conectar si fuera necesario.
- Un proceso con control de la misma sesión de usuario puede consultar métricas.
  El bus del monitor no ofrece operaciones para pedir tokens. Una sesión local
  comprometida no constituye una frontera segura. Protege la cuenta de usuario.
