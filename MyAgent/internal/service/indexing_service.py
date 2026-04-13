from dataclasses import dataclass
from uuid import uuid4

from langchain_core.documents import Document as LCDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter

from internal.model import Document, Segment, db
from internal.service.service import EmbeddingsService, JiebaService, VectorStoreService


@dataclass
class IndexingService:
    vector_store_service: VectorStoreService
    embeddings_service: EmbeddingsService
    jieba_service: JiebaService

    def build_documents(self, document_ids: list[str]) -> None:
        documents = Document.query.filter(Document.id.in_(document_ids)).all()
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=120,
            length_function=self.embeddings_service.calculate_token_count,
        )

        for document in documents:
            Segment.query.filter_by(document_id=document.id).delete()
            db.session.flush()

            chunks = splitter.split_text(document.text_content or "")
            lc_docs: list[LCDocument] = []
            for chunk in chunks:
                node_id = str(uuid4())
                keywords = self.jieba_service.extract_keywords(chunk)
                segment = Segment(
                    document_id=document.id,
                    dataset_id=document.dataset_id,
                    node_id=node_id,
                    content=chunk,
                    keywords=keywords,
                )
                db.session.add(segment)
                lc_docs.append(
                    LCDocument(
                        page_content=chunk,
                        metadata={
                            "dataset_id": str(document.dataset_id),
                            "document_id": str(document.id),
                            "document_name": document.name,
                            "node_id": node_id,
                        },
                    )
                )

            document.status = "completed"
            db.session.commit()

            if lc_docs:
                self.vector_store_service.add_documents(lc_docs)
