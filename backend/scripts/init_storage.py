"""Idempotently create the private local document bucket; do not change public policy."""

from minio import Minio

from app.core.config import Settings

settings = Settings()
client = Minio(
    settings.minio_endpoint,
    access_key=settings.minio_access_key.get_secret_value(),
    secret_key=settings.minio_secret_key.get_secret_value(),
    secure=settings.minio_secure,
)
if not client.bucket_exists(settings.minio_bucket_name):
    client.make_bucket(settings.minio_bucket_name)
print("Document bucket exists. No public bucket policy has been configured.")
