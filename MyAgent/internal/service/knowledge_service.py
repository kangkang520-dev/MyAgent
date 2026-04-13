from dataclasses import dataclass
from io import BytesIO

from PyPDF2 import PdfReader
from docx import Document as DocxDocument
from werkzeug.datastructures import FileStorage

from internal.model import Dataset, Document, db
from internal.service.cos_service import CosService
from internal.service.indexing_service import IndexingService
from internal.service.retrieval_service import RetrievalService


@dataclass
class KnowledgeService:
    cos_service: CosService
    indexing_service: IndexingService
    retrieval_service: RetrievalService

    def ensure_default_dataset(self) -> Dataset:
        dataset = Dataset.query.filter_by(name="默认知识库").first()
        if dataset is None:
            dataset = Dataset(name="默认知识库")
            db.session.add(dataset)
            db.session.commit()
        return dataset

    def _extract_text(self, file: FileStorage, file_bytes: bytes) -> str:
        filename = (file.filename or "").lower()
        if filename.endswith(".txt") or filename.endswith(".md") or filename.endswith(".csv"):
            return file_bytes.decode("utf-8", errors="ignore")
        if filename.endswith(".pdf"):
            reader = PdfReader(BytesIO(file_bytes))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        if filename.endswith(".docx"):
            doc = DocxDocument(BytesIO(file_bytes))
            return "\n".join(paragraph.text for paragraph in doc.paragraphs)
        return file_bytes.decode("utf-8", errors="ignore")

    def upload_and_index(self, dataset_id: str | None, file: FileStorage):
        if file is None or not file.filename:
            raise ValueError("请选择要上传的文件")

        dataset = db.session.get(Dataset, dataset_id) if dataset_id else self.ensure_default_dataset()
        if dataset is None:
            raise ValueError("知识库不存在")

        file.stream.seek(0)
        file_bytes = file.stream.read()
        text_content = self._extract_text(file, file_bytes).strip()
        if not text_content:
            raise ValueError("文件未解析出可用文本")

        upload_file_record = self.cos_service.upload_file(file, file_bytes=file_bytes)
        new_doc = Document(
            dataset_id=dataset.id,
            upload_file_id=upload_file_record.id,
            name=file.filename,
            text_content=text_content,
            status="indexing",
        )
        db.session.add(new_doc)
        db.session.commit()

        self.indexing_service.build_documents([str(new_doc.id)])
        db.session.refresh(new_doc)
        return new_doc

    def search_knowledge(self, dataset_id: str | None, query: str):
        target_dataset = dataset_id or str(self.ensure_default_dataset().id)
        return self.retrieval_service.search_in_datasets(dataset_ids=[target_dataset], query=query)

    def list_documents(self, dataset_id: str | None = None):
        dataset = db.session.get(Dataset, dataset_id) if dataset_id else self.ensure_default_dataset()
        docs = (
            Document.query.filter_by(dataset_id=dataset.id)
            .order_by(Document.created_at.desc())
            .all()
        )
        return dataset, docs

    def delete_document(self, document_id: str) -> None:
        document = db.session.get(Document, document_id)
        if document is None:
            raise ValueError("文档不存在")

        upload_file = document.upload_file
        node_ids = [segment.node_id for segment in document.segments if segment.node_id]
        if node_ids:
            self.retrieval_service.vector_store_service.delete_ids(node_ids)

        if upload_file:
            self.cos_service.delete_file(upload_file.key, upload_file.storage_backend)

        for segment in list(document.segments):
            db.session.delete(segment)
        db.session.delete(document)

        if upload_file and not upload_file.documents:
            db.session.delete(upload_file)

        db.session.commit()
