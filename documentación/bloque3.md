# Bloque 3 · Data Lake con MinIO

## Despliegue del Data Lake

El Data Lake ya está desplegado. Se ha añadido al `docker-compose.yml` un servicio de almacenamiento de objetos compatible con S3 (MinIO), en la misma red `bigdata-net` que MongoDB y con un volumen persistente propio (`minio-data`).

| Elemento | Valor |
|---|---|
| Contenedor | `bigdata-minio` |
| API S3 | `http://localhost:9000` |
| Consola web | `http://localhost:9001` |
| Usuario | `admin` |
| Contraseña | variable `MINIO_PASSWORD` del fichero `.env` |
| Volumen | `minio-data` |
| Bucket | `datalake` |

Para levantarlo:

```bash
docker compose up -d minio
```

> [!NOTE]
> La contraseña no se guarda en el repositorio: se lee de la variable `MINIO_PASSWORD` definida en el fichero `.env`.

## Bucket `datalake` en la consola de MinIO

Consola web de MinIO con el bucket `datalake` creado:

![Bucket datalake en la consola de MinIO](../docs/minio-bucket-datalake.png)

## Zonas y particiones del Data Lake

El bucket `datalake` se organiza en dos zonas, las dos particionadas por curso académico con el formato `clave=valor` (estilo Hive), que reconocen directamente Spark, Athena, DuckDB o pandas/pyarrow:

| Zona | Contenido | Formato | Script que la genera |
|---|---|---|---|
| `raw/` | Copia exacta de los ficheros ingestados en el Bloque 1, sin modificar | JSON | `ingesta/scripts/mini_io/ingesta_itaca_datalake.py` |
| `trusted/` | Los mismos datos convertidos a formato columnar | Parquet | `ingesta/scripts/mini_io/generar_trusted.py` |

### Árbol de zonas y particiones generado

```text
datalake/
├── raw/
│   ├── anyo=2021/
│   │   ├── alumnos.json
│   │   ├── calificaciones.json
│   │   ├── contenidos.json
│   │   └── cursos.json
│   ├── anyo=2022/
│   │   └── … (mismos 4 ficheros)
│   ├── anyo=2023/
│   │   └── …
│   ├── anyo=2024/
│   │   └── …
│   └── anyo=2025/
│       └── …
└── trusted/
    ├── anyo=2021/
    │   ├── alumnos.parquet
    │   ├── calificaciones.parquet
    │   ├── contenidos.parquet
    │   └── cursos.parquet
    ├── anyo=2022/
    │   └── … (mismos 4 ficheros)
    ├── anyo=2023/
    │   └── …
    ├── anyo=2024/
    │   └── …
    └── anyo=2025/
        └── …
```

En total, **40 objetos**: 5 particiones × 4 tablas en cada zona.

### Ejecución

Con MinIO levantado y el `.env` configurado (`MINIO_PASSWORD`, `MINIO_BUCKET_NAME`):

```bash
# 1. Subir los JSON de ingesta/data/raw/<año>/ a la zona raw
python ingesta/scripts/mini_io/ingesta_itaca_datalake.py

# 2. Convertir cada JSON de raw a Parquet en la zona trusted
python ingesta/scripts/mini_io/generar_trusted.py
```

`generar_trusted.py` mantiene la misma ruta de partición (`raw/anyo=2021/alumnos.json` → `trusted/anyo=2021/alumnos.parquet`) y al terminar muestra el tamaño total de cada zona.

## Clave de particionado: `anyo` vs `fecha`

Se particiona por **`anyo`** (curso académico) y no por una fecha concreta:

| Criterio | `anyo` | `fecha` |
|---|---|---|
| Presencia en las tablas | Las 4 tablas tienen el campo `anyo` | Solo `alumnos` tiene fechas (`fecha_nac`, `fecha_matricula`, `fecha_ingreso_centro`). `calificaciones`, `cursos` y `contenidos` no tienen ninguna, así que no se podrían particionar igual |
| Origen de los datos | ITACA exporta los datos por curso académico: la ingesta ya llega separada en `raw/2021` … `raw/2025` | No hay extracciones diarias: los datos no se generan ni se cargan por día |
| Nº de particiones | 5 (una por curso) | Solo `fecha_matricula` tiene **230 días distintos** → cientos de carpetas con ~30 alumnos cada una |
| Tamaño por fichero | Entre ~7 KB y ~120 KB en Parquet por tabla y año: pocos ficheros y suficientemente grandes | Miles de ficheros diminutos (*small files problem*): más peticiones a S3 y más metadatos que datos |
| Consultas del análisis | El dashboard filtra y compara por curso académico (notas por curso, evolución entre años, repetidores…) → *partition pruning* directo | Ninguna consulta habitual filtra por un día concreto de matrícula |
| Relación entre tablas | Alumnos, calificaciones y módulos se cruzan por `anyo` (ver Bloque 2), así que todas las tablas de un mismo curso quedan en la misma carpeta | Las tablas de un mismo curso quedarían repartidas con criterios distintos |

> [!NOTE]
> El volumen del proyecto es pequeño (unos 6 MB de JSON por año). Una partición más fina que `anyo` solo añadiría ficheros sin mejorar el rendimiento. Si en el futuro hubiera cargas incrementales (por ejemplo, calificaciones de cada evaluación), se podría añadir un segundo nivel `anyo=2025/evaluacion=01/` sin romper la estructura actual.

## Comparativa de tamaño: raw (JSON) vs trusted (Parquet)

Tamaños reales de los objetos del bucket `datalake`, sumando los 5 cursos (2021-2025):

| Tabla | Filas | raw (JSON) | trusted (Parquet) | Reducción | Factor |
|---|---:|---:|---:|---:|---:|
| `alumnos` | 7.193 | 3,31 MB | 216,3 KB | 93,6 % | ×15,7 |
| `calificaciones` | 106.814 | 25,63 MB | 390,0 KB | 98,5 % | ×67,3 |
| `contenidos` | 1.688 | 0,35 MB | 61,9 KB | 82,8 % | ×5,8 |
| `cursos` | 413 | 0,09 MB | 35,6 KB | 59,7 % | ×2,5 |
| **Total** | **116.108** | **29,37 MB** | **703,8 KB** | **97,7 %** | **×42,7** |

Por qué Parquet ocupa tanto menos:

- **JSON repite los nombres de los campos** en cada registro y se guarda con sangría: en `calificaciones`, cada nota (`"nota_numerica": "0"`) arrastra ~9 claves y varias líneas de espacios.
- **Parquet es columnar**: guarda juntos todos los valores de una columna y les aplica codificación por diccionario y RLE. Columnas muy repetitivas como `anyo`, `evaluacion`, `ensenanza`, `curso` o `tipo_nota` se quedan casi en nada, y además se comprimen con Snappy.
- **Cuanto más grande y repetitiva es la tabla, más se gana**: `calificaciones` (la más grande) baja ×67, mientras que `cursos` (413 filas) solo ×2,5, porque en ficheros tan pequeños pesan más las cabeceras y metadatos propios de Parquet.

> [!NOTE]
> Además de ocupar menos, Parquet guarda el esquema y permite leer solo las columnas necesarias, así que la zona `trusted` es la que deben consumir las siguientes fases (análisis y dashboard).
