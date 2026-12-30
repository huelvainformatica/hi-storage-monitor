# Manual de usuario de la 0.5.0

## Ver una unidad

Pulsa la tarjeta o selecciónala con el teclado y pulsa Intro. El selector
superior permite cambiar de cuenta o disco. Prueba 7D, 30D, 90D y 1A. El
desplegable alterna GB decimales y porcentaje. El cursor muestra la fecha
local y la capacidad del punto más cercano. Mínimo y máximo corresponden
al periodo elegido. Un hueco indica que faltan lecturas. Una línea plana
significa que hay mediciones del mismo valor.

El panel de Drive incluye la cuota global, el uso de Drive y la papelera
como parte del total. El desplegable ofrece también la serie de la
papelera. Su tamaño es una cota orientativa del espacio recuperable.
El botón abre https://drive.google.com/drive/trash en el navegador.
Comprueba allí la cuenta activa, que puede diferir de la del monitor.
El monitor no borra archivos ni amplía los permisos.

## Personalizar avisos

Abre el engranaje, **Monitorización e historial de alertas** o pulsa una
tarjeta y cambia de pestaña. Selecciona la unidad antes de editar. Pulsa
**Guardar ajustes** antes de cambiar de unidad. Los ajustes del centro
son individuales. **Restaurar ajustes** devuelve la monitorización de la
unidad a sus valores iniciales y conserva las cuentas y las muestras.

| Control | Valor inicial | Efecto |
|---|---|---|
| Informativa, importante y crítica | 70, 85 y 95 % | Deben ir en orden creciente. Se requieren dos puntos de descenso para abandonar cada nivel. |
| Disponible y papelera | 0 GB | Cero desactiva el límite. Con un valor positivo se aplica un margen del 5 % al recuperarse. |
| Sin conexión | 30 min | Afecta a las cuentas remotas. Un USB retirado no genera este aviso. |
| Sensibilidad | 2 | 1 exige un crecimiento mayor, 3 detecta aumentos menores. |
| Silencio | 0 a 0 | Horas iguales desactivan la franja. De 22 a 7 incluye medianoche. |
| Predicciones | Activadas | Avisos por debajo de 30 y 7 días, con dos días de margen de salida. |
| Retención | 365 días | Intervalo de 7 a 3650 días. Un periodo corto limita las estadísticas. |

**Posponer 2 h** y **Reanudar avisos** actúan inmediatamente.
Las notificaciones se entregan a Plasma con urgencia normal para respetar
No molestar. La urgencia visual de la aplicación se expresa en el texto.
El historial muestra los 200 eventos más recientes de la unidad y marca
el silencio aplicado por HI. Plasma decide si presenta una ventana emergente.
Las incidencias de autorización se distinguen de una caída de red. Un aviso
de crecimiento indica el cambio observado, sin atribuirlo a archivos o tareas.

## Gestionar datos

**Histórico** exporta las muestras de la unidad a un CSV nuevo. Elige un
nombre libre en una carpeta local privada. La exportación no sobrescribe
archivos. **Borrar histórico local** pide confirmación y borra las mediciones
y eventos de esa unidad. Conserva los umbrales, el estado antirrepetición
y la conexión. La recopilación continúa con las nuevas lecturas.
La limpieza diaria aplica las reducciones de retención al día siguiente.
No se trata de borrado seguro del soporte físico.
