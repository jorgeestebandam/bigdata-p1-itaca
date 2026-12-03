import logging
from pathlib import Path
from dotenv import load_dotenv
import os
import sys

sys.path.append(str(Path(__file__).resolve().parents[3]))
from mini_io.conexion import connect_db

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BUCKET_NAME = os.getenv("MINIO_BUCKET_NAME")
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
RAW_DIR = Path(BASE_DIR / "ingesta" / "data" / "raw")
DIRECTORY_NAMES = ["2021", "2022", "2023", "2024", "2025"]
FILE_NAMES = ["alumnos.json", "calificaciones.json", "cursos.json", "contenidos.json"]


def connect():
    s3 = connect_db() 
    return s3

def upload_files(s3):
    for directory in DIRECTORY_NAMES:
        for file_name in FILE_NAMES:
            file_path = RAW_DIR / directory / file_name
            if not file_path.exists():
                logger.warning(f"El archivo {file_path} no existe. Se omitirá.")
                continue

            s3_key = f"raw/anyo={directory}/{file_name}"
            try:
                s3.upload_file(str(file_path),BUCKET_NAME, s3_key)
                logger.info(f"Archivo {file_path} subido a MinIO como {s3_key}.")
            except Exception as e:
                logger.error(f"No se pudo subir el archivo {file_path} a MinIO: {e}")

def main():
    s3 = connect()
    if not s3:
        logger.error("No se pudo conectar con MinIO.")
        return

    upload_files(s3)

if __name__ == "__main__":
    main()
