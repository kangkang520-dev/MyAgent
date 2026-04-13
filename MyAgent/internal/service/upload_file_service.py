from dataclasses import dataclass

from internal.model import UploadFile, db


@dataclass
class UploadFileService:
    """UploadFile 的最小数据库写入服务。"""

    def create_upload_file(self, **kwargs) -> UploadFile:
        record = UploadFile(**kwargs)
        db.session.add(record)
        db.session.commit()
        return record
