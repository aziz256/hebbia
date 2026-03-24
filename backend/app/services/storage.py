import os
import boto3
from botocore.exceptions import ClientError, EndpointResolutionError
from app.config import get_settings

settings = get_settings()

LOCAL_STORAGE_DIR = os.path.join(os.path.dirname(__file__), "../../local_storage")


def _local_path(key: str) -> str:
    path = os.path.join(LOCAL_STORAGE_DIR, key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def _s3_available() -> bool:
    try:
        client = _get_s3_client()
        client.list_buckets()
        return True
    except Exception:
        return False


def _get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.storage_endpoint,
        aws_access_key_id=settings.storage_access_key,
        aws_secret_access_key=settings.storage_secret_key,
    )


def upload_file(file_content: bytes, doc_id: str, filename: str) -> str:
    key = f"{doc_id}/{filename}"
    if _s3_available():
        client = _get_s3_client()
        try:
            client.create_bucket(Bucket=settings.storage_bucket)
        except ClientError:
            pass
        client.put_object(Bucket=settings.storage_bucket, Key=key, Body=file_content)
    else:
        # Fall back to local filesystem
        with open(_local_path(key), "wb") as f:
            f.write(file_content)
    return key


def download_file(storage_url: str) -> bytes:
    if _s3_available():
        client = _get_s3_client()
        response = client.get_object(Bucket=settings.storage_bucket, Key=storage_url)
        return response["Body"].read()
    else:
        with open(_local_path(storage_url), "rb") as f:
            return f.read()
