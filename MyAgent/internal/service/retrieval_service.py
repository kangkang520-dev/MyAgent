from dataclasses import dataclass

from langchain_core.documents import Document as LCDocument

from internal.service.service import VectorStoreService


@dataclass
class RetrievalService:
    vector_store_service: VectorStoreService

    def search_in_datasets(self, dataset_ids: list[str], query: str, k: int = 4) -> list[LCDocument]:
        if not query:
            return []

        results = self.vector_store_service.similarity_search(query=query, k=max(k * 3, 8))
        allowed = {str(item) for item in dataset_ids if item}
        filtered = []
        for doc in results:
            dataset_id = str(doc.metadata.get("dataset_id", ""))
            if not allowed or dataset_id in allowed:
                filtered.append(doc)
            if len(filtered) >= k:
                break
        return filtered
