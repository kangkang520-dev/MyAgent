from dataclasses import dataclass

from flask import request

from internal.service.knowledge_service import KnowledgeService
from pkg.response import fail_json, success_json


@dataclass
class KnowledgeHandler:
    service: KnowledgeService

    def upload(self):
        try:
            dataset_id = request.form.get("dataset_id")
            file = request.files.get("file")
            doc = self.service.upload_and_index(dataset_id, file)
            return success_json(
                {
                    "doc_id": str(doc.id),
                    "dataset_id": str(doc.dataset_id),
                    "status": doc.status,
                    "name": doc.name,
                    "text_content": doc.text_content,
                }
            )
        except Exception as exc:
            return fail_json(str(exc))

    def search(self):
        dataset_id = request.args.get("dataset_id")
        query = request.args.get("query", "")
        results = self.service.search_knowledge(dataset_id, query)
        return success_json(
            [
                {
                    "content": item.page_content,
                    "metadata": item.metadata,
                }
                for item in results
            ]
        )

    def delete(self, document_id):
        try:
            self.service.delete_document(document_id)
            return success_json("删除成功")
        except Exception as exc:
            return fail_json(str(exc))
