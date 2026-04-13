import os

from flask import Flask
from sqlalchemy import inspect

from internal.handler.chat_handler import ChatHandler
from internal.handler.knowledge_handler import KnowledgeHandler
from internal.service.chat_service import ChatService
from internal.service.cos_service import CosService
from internal.service.indexing_service import IndexingService
from internal.service.knowledge_service import KnowledgeService
from internal.service.retrieval_service import RetrievalService
from internal.service.service import EmbeddingsService, JiebaService, VectorStoreService
from internal.service.upload_file_service import UploadFileService
from pkg.sqlalchemy import db
from flask_migrate import Migrate

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:123456@127.0.0.1:3307/llmops_mini_0320",
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)
migrate = Migrate(app, db)

jieba_service = JiebaService()
embeddings_service = EmbeddingsService()
vector_store_service = VectorStoreService()
upload_file_service = UploadFileService()
cos_service = CosService(upload_file_service=upload_file_service)
retrieval_service = RetrievalService(vector_store_service=vector_store_service)
indexing_service = IndexingService(
    vector_store_service=vector_store_service,
    embeddings_service=embeddings_service,
    jieba_service=jieba_service,
)
knowledge_service = KnowledgeService(
    cos_service=cos_service,
    indexing_service=indexing_service,
    retrieval_service=retrieval_service,
)
chat_service = ChatService(retrieval_service=retrieval_service)
chat_handler = ChatHandler(chat_service=chat_service, knowledge_service=knowledge_service)
knowledge_handler = KnowledgeHandler(service=knowledge_service)


@app.route("/")
def index():
    return chat_handler.index()


@app.route("/knowledge")
def knowledge():
    return chat_handler.knowledge()


@app.route("/knowledge/upload", methods=["POST"])
def k_upload():
    return knowledge_handler.upload()


@app.route("/knowledge/search", methods=["GET"])
def k_search():
    return knowledge_handler.search()


@app.route("/knowledge/documents/<document_id>", methods=["DELETE"])
def k_delete(document_id):
    return knowledge_handler.delete(document_id)


@app.route("/tool")
def tool_selection():
    return chat_handler.tool_selection()


@app.route("/memory")
def memory_management():
    return chat_handler.memory_management()


@app.route("/chat/messages/<session_id>")
def get_messages(session_id):
    return chat_handler.get_messages(session_id)


@app.route("/chat/sessions/<session_id>", methods=["DELETE"])
def delete_session(session_id):
    return chat_handler.delete_session(session_id)


@app.route("/agent/chat", methods=["POST"])
def chat():
    return chat_handler.chat()


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        knowledge_service.ensure_default_dataset()
        try:
            db.session.execute(db.text("SELECT 1"))
            display_uri = app.config["SQLALCHEMY_DATABASE_URI"].split("@")[-1]
            inspector = inspect(db.engine)
            print("\n" + "=" * 50)
            print("数据库连接成功")
            print(f"数据库地址: {display_uri}")
            print(f"已存在表: {inspector.get_table_names()}")
            print("=" * 50 + "\n")
        except Exception as exc:
            print(f"\n数据库连接失败: {exc}\n")

    app.run(debug=True, port=5000)
