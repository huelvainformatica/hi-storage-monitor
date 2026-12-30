# SQLite y estimaciones locales

## Persistencia

Se usa sqlite3 de Python con SQLite 3.35 o posterior y funciones JSON.
El directorio es `$XDG_STATE_HOME/hi-storage-monitor`, por defecto
`~/.local/state/hi-storage-monitor`, modo 0700. Mantén XDG_STATE_HOME
fuera de cualquier carpeta sincronizada. El archivo history.sqlite3 tiene
modo 0600. Se rechazan enlaces en el archivo y el directorio final.
La base no está cifrada. WAL y SHM pueden existir mientras esté abierta.
No copies el archivo principal en caliente sin su WAL. Para una copia
coherente usa la API de respaldo de SQLite.

El esquema se migra con user_version y BEGIN IMMEDIATE. La versión 1 crea
samples, settings, states y events. La 2 añade maintenance. Un esquema
posterior se rechaza. SQLite recupera o descarta transacciones interrumpidas.
Ante corrupción, conserva la base y los archivos auxiliares para diagnóstico
local. No se destruye ni se reconstruye automáticamente.

La clave primaria de samples combina unidad opaca y segundos Unix UTC.
El índice age y el índice de eventos por unidad y hora permiten retención
y consultas. Las columnas del CSV son unit, ts, status, total, used,
available, percent, drive, trash y step. Las capacidades se expresan en bytes.
Los valores no disponibles quedan vacíos. step indica resolución nominal
en segundos. Las tablas de estado guardan niveles, tiempos y preferencias
por clave. No se guardan alias, rutas de archivos ni credenciales.

Cada cuarto de hora UTC se guarda la primera observación disponible por
unidad, además de cambios de estado. Se toma la hora de la lectura real
para cuotas válidas. Las lecturas antiguas, duplicadas o anteriores al
último punto no rellenan huecos. Un fallo aporta el estado y capacidades
nulas. La limpieza diaria elimina lo vencido y, para horas completas con
cuatro lecturas de más de 31 días, conserva cierre, extremos de uso y
extremos variables de papelera. No se inventan medias en periodos vacíos.

## Tendencias

1. Se usa el último segmento de cuota comparable. Un cambio superior al
   2 % o pasar a una cuota indefinida separa segmentos. Las diferencias
   a 1, 7 y 30 días usan lecturas a menos de media hora de la referencia.
2. Se toman hasta 30 ventanas consecutivas de 24 h hacia atrás desde la
   última lectura. Cada una requiere 64 cuartos distintos de 96. Se exigen
   siete ventanas y siete días transcurridos. La mediana diaria suaviza picos.
3. La pendiente Theil–Sen es la mediana de todas las diferencias entre
   medianas diarias divididas por los días que las separan. La dispersión
   robusta se estima mediante 1,4826 veces la desviación absoluta mediana.
4. Se omite la fecha sin cuota, ante un salto reciente, liberaciones grandes,
   crecimientos por debajo de 1 MB/día o del 0,001 % diario, menos del 70 %
   de pasos positivos, dispersión residual superior al 18 % del crecimiento
   acumulado estimado o mediana de los tres últimos pasos no positiva.
   Se limita el horizonte a 3650 días. Una rotación todavía desconocida
   puede parecer crecimiento sostenido hasta que se observe el primer ciclo.
5. Días restantes = techo del espacio disponible dividido por la pendiente.
   Fiabilidad alta a partir de 21 ventanas con ruido inferior a dos días de
   crecimiento. Media en el resto de predicciones admitidas. Son categorías
   heurísticas y no intervalos estadísticos de confianza.

Para cambios de unas dos horas se comparan pares distantes 110 a 130 minutos
con al menos 96 diferencias históricas anteriores. Se combinan 1 GB, el 1 %
de la cuota o uso, el percentil 98 multiplicado por 1,25 y la mediana más
seis dispersiones robustas. La sensibilidad multiplica el máximo por 1,6,
1 o 0,6 con un suelo del 105 % del percentil 98. Se limita el aviso a uno
por día y unidad. El modelo no identifica procesos ni inspecciona archivos.
