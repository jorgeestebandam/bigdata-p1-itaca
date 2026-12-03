import io
import json
import logging
import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

sys.path.append(str(Path(__file__).resolve().parents[3]))
from mini_io.conexion import connect_db

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BUCKET = os.getenv("MINIO_BUCKET_NAME")
RAW_PREFIX = "raw/"
TRUSTED_PREFIX = "trusted/"


def listar_jsons(s3):
    """Devuelve las claves de todos los .json bajo raw/."""
    claves = []
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=BUCKET, Prefix=RAW_PREFIX):
        for obj in page.get("Contents", []):
            if obj["Key"].endswith(".json"):
                claves.append(obj["Key"])
    return claves


def json_a_dataframe(contenido: bytes) -> pd.DataFrame:
    data = json.loads(contenido.decode("utf-8"))
    # Si el JSON es {"alumnos": [...]}, nos quedamos con la lista
    if isinstance(data, dict) and len(data) == 1:
        data = next(iter(data.values()))
    return pd.DataFrame(data)


def convertir(s3, clave_raw: str):
    obj = s3.get_object(Bucket=BUCKET, Key=clave_raw)
    df = json_a_dataframe(obj["Body"].read())

    buffer = io.BytesIO()
    df.to_parquet(buffer, index=False, engine="pyarrow")
    buffer.seek(0)

    clave_trusted = (
        TRUSTED_PREFIX + clave_raw[len(RAW_PREFIX):]
    ).removesuffix(".json") + ".parquet"

    s3.put_object(Bucket=BUCKET, Key=clave_trusted, Body=buffer.getvalue())
    logger.info(f"{clave_raw} -> {clave_trusted} ({len(df)} filas)")


def tamano_total(s3, prefijo: str) -> int:
    total = 0
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=BUCKET, Prefix=prefijo):
        total += sum(o["Size"] for o in page.get("Contents", []))
    return total


def main():
    s3 = connect_db()
    if not s3:
        logger.error("No se pudo conectar con MinIO.")
        return

    claves = listar_jsons(s3)
    if not claves:
        logger.warning(f"No hay JSON bajo {BUCKET}/{RAW_PREFIX}")
        return

    for clave in claves:
        try:
            convertir(s3, clave)
        except Exception as e:
            logger.error(f"Error convirtiendo {clave}: {e}")

    # Para la comparativa del README
    raw = tamano_total(s3, RAW_PREFIX)
    trusted = tamano_total(s3, TRUSTED_PREFIX)
    logger.info(f"Tamaño raw (JSON):        {raw / 1024:.1f} KB")
    logger.info(f"Tamaño trusted (Parquet): {trusted / 1024:.1f} KB")
    if raw and trusted:
        logger.info(f"Reducción: {100 * (1 - trusted / raw):.1f} %")

if __name__ == "__main__":
    main()