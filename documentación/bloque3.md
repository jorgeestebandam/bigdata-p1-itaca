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
