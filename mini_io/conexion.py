import os
import boto3
from botocore.client import Config
from dotenv import load_dotenv

load_dotenv()


def connect_db():

    s3 = boto3.client(
        "s3",
        endpoint_url="http://localhost:9000",
        aws_access_key_id="admin",
        aws_secret_access_key=os.getenv("MINIO_PASSWORD"),
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )

    try:
        s3.list_buckets()  # hace de "ping"
    except Exception as e:
        raise ConnectionError(
            "No se pudo conectar con MinIO (¿está levantado el contenedor?)."
        ) from e

    return s3
