import base64
import json
from dataclasses import dataclass

from flask import current_app

from internal.core.agent import MiniAgent
from internal.core.agent_queue_manager import AgentQueueManager
from internal.core.tools import all_tools
from internal.model import ChatMessage, ChatSession, Dataset, db
from internal.service.retrieval_service import RetrievalService


@dataclass
class ChatService:
    retrieval_service: RetrievalService

    def get_all_sessions(self):
        return ChatSession.query.order_by(ChatSession.created_at.desc()).all()

    def get_session_messages(self, session_id):
        messages = (
            ChatMessage.query.filter_by(session_id=session_id)
            .order_by(ChatMessage.created_at.asc())
            .all()
        )
        return [{"role": m.role, "content": m.content, "images": m.images or []} for m in messages]

    def delete_session(self, session_id):
        session = db.session.get(ChatSession, session_id)
        if session:
            db.session.delete(session)
            db.session.commit()

    def _build_query_with_knowledge(self, query: str, use_knowledge: bool) -> str:
        if not use_knowledge:
            return query
        datasets = Dataset.query.all()
        dataset_ids = [str(item.id) for item in datasets]
        docs = self.retrieval_service.search_in_datasets(dataset_ids=dataset_ids, query=query, k=4)
        if not docs:
            return query

        snippets = []
        for index, doc in enumerate(docs, start=1):
            snippets.append(
                f"[知识片段{index}] 文档: {doc.metadata.get('document_name', '未命名文档')}\n{doc.page_content}"
            )
        context = "\n\n".join(snippets)
        return (
            "回答用户问题时，请优先参考下面的知识库片段；如果片段不足以支持结论，要明确说明。\n\n"
            f"{context}\n\n用户问题：{query}"
        )

    def _build_query_with_memory(self, query: str, use_memory: bool) -> str:
        if not use_memory:
            return query
        memories = self.get_mock_memories()
        if not memories:
            return query
        memory_context = "\n".join(
            f"- {item['content']}" for item in memories[:5]
        )
        return f"回答前请参考以下记忆信息：\n{memory_context}\n\n当前问题：{query}"

    def handle_agent_chat(self, query, session_id, files, use_knowledge=False, use_memory=False):
        app = current_app._get_current_object()
        file_texts = []
        image_b64_list = []

        for file in files:
            if not file or not file.filename:
                continue
            is_image = file.content_type.startswith("image/") or file.filename.lower().endswith(
                (".png", ".jpg", ".jpeg", ".gif", ".webp")
            )
            file.seek(0)
            if is_image:
                image_b64_list.append(base64.b64encode(file.read()).decode("utf-8"))
            else:
                try:
                    file_texts.append(file.read().decode("utf-8"))
                except Exception:
                    continue

        full_text_query = query
        if file_texts:
            full_text_query += "\n\n附件内容：\n" + "\n".join(file_texts)
        full_text_query = self._build_query_with_memory(full_text_query, use_memory=use_memory)
        full_text_query = self._build_query_with_knowledge(full_text_query, use_knowledge=use_knowledge)

        if not session_id or session_id in {"null", "undefined", ""}:
            title = query[:15] + "..." if len(query) > 15 else (query or "新对话")
            new_session = ChatSession(title=title)
            db.session.add(new_session)
            db.session.flush()
            session_id = str(new_session.id)

        db.session.add(ChatMessage(session_id=session_id, role="user", content=query, images=image_b64_list))
        db.session.commit()

        qm = AgentQueueManager()
        agent = MiniAgent(tools=all_tools, queue_manager=qm)
        agent.run(full_text_query, image_b64_list)

        def stream_with_session():
            yield f"event: session_id\ndata: {json.dumps(session_id)}\n\n"
            ai_full_content = ""
            for event in qm.listen():
                if "agent_message" in event:
                    try:
                        ai_full_content += json.loads(event.split("data: ", 1)[1].strip())
                    except Exception:
                        pass
                yield event

            if ai_full_content:
                with app.app_context():
                    db.session.add(ChatMessage(session_id=session_id, role="ai", content=ai_full_content))
                    db.session.commit()

        return stream_with_session(), session_id

    def get_mock_memories(self):
        sessions = ChatSession.query.order_by(ChatSession.created_at.desc()).limit(10).all()
        memories = []
        summary_candidates = []

        for session in sessions:
            messages = sorted(session.messages, key=lambda item: item.created_at)
            user_texts = [msg.content for msg in messages if msg.role == "user" and msg.content]
            ai_texts = [msg.content for msg in messages if msg.role == "ai" and msg.content]
            combined_user = "；".join(user_texts[:2])
            combined_ai = "；".join(ai_texts[:1])
            if combined_user or combined_ai:
                summary_candidates.append(
                    {
                        "timestamp": session.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                        "content": f"对话摘要：用户关注 {combined_user[:100] or '未记录'}。系统回应要点 {combined_ai[:120] or '未记录'}。",
                        "type": "summary",
                    }
                )

        for index, item in enumerate(summary_candidates[:7], start=1):
            memories.append(
                {
                    "id": f"summary-{index}",
                    "timestamp": item["timestamp"],
                    "content": item["content"],
                    "type": item["type"],
                }
            )

        recent_messages = (
            ChatMessage.query.order_by(ChatMessage.created_at.desc())
            .limit(3)
            .all()
        )
        for index, message in enumerate(reversed(recent_messages), start=1):
            memories.append(
                {
                    "id": f"recent-{index}",
                    "timestamp": message.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "content": f"最近对话完整保留 [{message.role}]：{message.content or ''}",
                    "type": "recent",
                }
            )

        while len(memories) < 10:
            next_index = len(memories) + 1
            fallback_type = "summary" if len(memories) < 7 else "recent"
            memories.append(
                {
                    "id": f"fallback-{next_index}",
                    "timestamp": "无历史数据",
                    "content": "暂无足够历史对话生成记忆内容。",
                    "type": fallback_type,
                }
            )

        return memories[:10]
