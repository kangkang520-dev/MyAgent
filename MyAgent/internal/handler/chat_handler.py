from dataclasses import dataclass

from flask import render_template, request

from internal.service.chat_service import ChatService
from internal.service.knowledge_service import KnowledgeService
from pkg.response import success_json, sse_response


@dataclass
class ChatHandler:
    chat_service: ChatService
    knowledge_service: KnowledgeService

    def index(self):
        sessions = self.chat_service.get_all_sessions()
        return render_template("chat.html", active_page="chat", sessions=sessions)

    def knowledge(self):
        dataset, documents = self.knowledge_service.list_documents()
        return render_template(
            "knowledgeBase.html",
            active_page="knowledge",
            dataset=dataset,
            documents=documents,
            sessions=self.chat_service.get_all_sessions(),
        )

    def tool_selection(self):
        return render_template(
            "tool.html",
            active_page="tool",
            sessions=self.chat_service.get_all_sessions(),
        )

    def memory_management(self):
        memories = self.chat_service.get_mock_memories()
        return render_template(
            "memory.html",
            active_page="memory",
            memories=memories,
            sessions=self.chat_service.get_all_sessions(),
        )

    def get_messages(self, session_id):
        return success_json(self.chat_service.get_session_messages(session_id))

    def delete_session(self, session_id):
        self.chat_service.delete_session(session_id)
        return success_json("删除成功")

    def chat(self):
        query = request.form.get("query", "")
        session_id = request.form.get("session_id")
        files = request.files.getlist("files")
        use_knowledge = request.form.get("use_knowledge", "true").lower() == "true"
        use_memory = request.form.get("use_memory", "true").lower() == "true"
        event_stream, _ = self.chat_service.handle_agent_chat(
            query,
            session_id,
            files,
            use_knowledge=use_knowledge,
            use_memory=use_memory,
        )
        return sse_response(event_stream)
