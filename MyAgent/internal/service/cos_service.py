import os
import uuid
from dataclasses import dataclass
from datetime import datetime

from qcloud_cos import CosConfig, CosS3Client
from werkzeug.datastructures import FileStorage

from internal.model import UploadFile
from internal.service.upload_file_service import UploadFileService


ALLOWED_EXTENSIONS = {
    "txt",
    "pdf",
    "doc",
    "docx",
    "md",
    "csv",
    "xls",
    "xlsx",
    "png",
    "jpg",
    "jpeg",
    "gif",
    "webp",
}


@dataclass
class CosService:
    upload_file_service: UploadFileService

    def _get_client(self) -> CosS3Client:
        conf = CosConfig(
            Region=os.getenv("COS_REGION"),
            SecretId=os.getenv("COS_SECRET_ID"),
            SecretKey=os.getenv("COS_SECRET_KEY"),
            Scheme=os.getenv("COS_SCHEME", "https"),
        )
        return CosS3Client(conf)

    def _get_bucket(self) -> str:
        return os.getenv("COS_BUCKET", "")

    def _cos_ready(self) -> bool:
        required = [
            os.getenv("COS_REGION"),
            os.getenv("COS_SECRET_ID"),
            os.getenv("COS_SECRET_KEY"),
            os.getenv("COS_BUCKET"),
        ]
        return all(required)

    def upload_file(self, file: FileStorage, file_bytes: bytes | None = None) -> UploadFile:
        filename = file.filename or ""
        extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if extension not in ALLOWED_EXTENSIONS:
            raise ValueError(f"不支持的文件类型: .{extension}")

        if file_bytes is None:
            file.stream.seek(0)
            file_bytes = file.stream.read()

        now = datetime.now()
        object_key = f"{now.year}/{now.month:02d}/{now.day:02d}/{uuid.uuid4()}.{extension}"
        storage_backend = "local"

        if self._cos_ready():
            client = self._get_client()
            client.put_object(
                Bucket=self._get_bucket(),
                Body=file_bytes,
                Key=object_key,
            )
            storage_backend = "cos"

        return self.upload_file_service.create_upload_file(
            name=filename,
            key=object_key,
            extension=extension,
            size=len(file_bytes),
            mime_type=file.mimetype,
            storage_backend=storage_backend,
        )

    def delete_file(self, key: str, storage_backend: str | None = None) -> None:
        if storage_backend != "cos":
            return
        if not key or not self._cos_ready():
            return
        client = self._get_client()
        client.delete_object(Bucket=self._get_bucket(), Key=key)

    @classmethod
    def get_file_url(cls, key: str) -> str | None:
        cos_domain = os.getenv("COS_DOMAIN")
        bucket = os.getenv("COS_BUCKET")
        region = os.getenv("COS_REGION")
        scheme = os.getenv("COS_SCHEME", "https")
        if cos_domain:
            return f"{cos_domain.rstrip('/')}/{key}"
        if bucket and region:
            return f"{scheme}://{bucket}.cos.{region}.myqcloud.com/{key}"
        return None
