from uuid import uuid4
from langchain_text_splitters import RecursiveCharacterTextSplitter
from internal.model import db, Document, Segment

class RAGEngine:
    def __init__(self, vector_service, jieba_service, embed_service):
        self.vector_service = vector_service
        self.jieba_service = jieba_service
        self.embed_service = embed_service

    def ingest_document(self, doc_name: str, raw_text: str):
        """
        精髓：1. 存储原文到 PG 
             2. RecursiveSplitter 切割 
             3. Jieba 提词 + OpenAI 向量化 
             4. 同步存入 PG 和 Weaviate
        """
        with db.auto_commit():
            # 1. 创建文档记录
            doc = Document(name=doc_name, text_content=raw_text)
            db.session.add(doc)
            db.session.flush() # 获取生成的 doc.id

            # 2. 切割 (使用原项目的递归切割器)
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=512, 
                chunk_overlap=50,
                length_function=self.embed_service.calculate_token_count
            )
            chunks = splitter.split_text(raw_text)

            # 3. 处理每个片段
            for content in chunks:
                keywords = self.jieba_service.extract_keywords(content)
                node_id = str(uuid4()) # 向量库中的唯一标识
                
                # 存入 PostgreSQL (Segment表)
                segment = Segment(
                    document_id=doc.id,
                    node_id=node_id,
                    content=content,
                    keywords=keywords
                )
                db.session.add(segment)

                # 存入 Weaviate (带上 metadata，方便日后过滤检索)
                self.vector_service.vector_store.add_texts(
                    texts=[content],
                    metadatas=[{"doc_id": str(doc.id), "keywords": keywords}],
                    ids=[node_id]
                )