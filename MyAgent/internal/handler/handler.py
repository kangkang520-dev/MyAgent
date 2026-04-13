from flask import request, Response
from .core.agent import MiniAgent
from .core.agent_queue_manager import AgentQueueManager

class ChatHandler:
    def chat_debug(self):
        query = request.json.get("query")
        qm = AgentQueueManager()
        agent = MiniAgent(tools=my_tools, queue_manager=qm)
        
        # 异步启动 Agent
        agent.run(query)
        
        # 主线程立即返回 SSE 流
        return Response(qm.listen(), mimetype='text/event-stream')