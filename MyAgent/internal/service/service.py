import os
from typing import List

import dotenv
import jieba.analyse
import tiktoken
import weaviate
from langchain_core.documents import Document as LCDocument
from langchain_openai import OpenAIEmbeddings
from langchain_weaviate import WeaviateVectorStore
from weaviate.auth import AuthApiKey

dotenv.load_dotenv()


class JiebaService:
    def extract_keywords(self, text: str, max_tags: int = 10) -> List[str]:
        return jieba.analyse.extract_tags(text, topK=max_tags)


class EmbeddingsService:
    def __init__(self):
        self.embeddings = None
        if os.getenv("OPENAI_API_KEY"):
            self.embeddings = OpenAIEmbeddings(
                model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
            )
        self.encoder = tiktoken.encoding_for_model("gpt-3.5-turbo")

    def calculate_token_count(self, text: str) -> int:
        return len(self.encoder.encode(text or ""))


class VectorStoreService:
    def __init__(self):
        self.enabled = bool(os.getenv("WEAVIATE_URL") and os.getenv("OPENAI_API_KEY"))
        self.client = None
        self.vector_store = None

        if not self.enabled:
            return

        api_key = os.getenv("WEAVIATE_API_KEY")
        auth = AuthApiKey(api_key) if api_key else None
        self.client = weaviate.connect_to_weaviate_cloud(
            cluster_url=os.getenv("WEAVIATE_URL"),
            auth_credentials=auth,
            skip_init_checks=True,
        )
        self.vector_store = WeaviateVectorStore(
            client=self.client,
            index_name=os.getenv("WEAVIATE_INDEX", "llmops_dataset"),
            text_key="text",
            embedding=OpenAIEmbeddings(
                model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
            ),
        )

    def add_documents(self, documents: list[LCDocument]) -> None:
        if not self.vector_store or not documents:
            return
        ids = [doc.metadata.get("node_id") for doc in documents]
        self.vector_store.add_documents(documents=documents, ids=ids)

    def similarity_search(self, query: str, k: int = 4) -> list[LCDocument]:
        if not self.vector_store:
            return []
        return self.vector_store.similarity_search(query=query, k=k)

    def delete_ids(self, ids: list[str]) -> None:
        if not self.client or not ids:
            return
        collection = self.client.collections.get(os.getenv("WEAVIATE_INDEX", "llmops_dataset"))
        for item_id in ids:
            try:
                collection.data.delete_by_id(item_id)
            except Exception:
                continue
