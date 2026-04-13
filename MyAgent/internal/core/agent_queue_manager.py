from queue import Queue
import json

class AgentQueueManager:
    def __init__(self):
        self.q = Queue()

    def publish(self, event_type, data):
        self.q.put({"event": event_type, "data": data})

    def listen(self):
        """生成器：供 Flask 返回流式内容"""
        while True:
            item = self.q.get()
            if item["event"] == "agent_end": break
            yield f"event: {item['event']}\ndata: {json.dumps(item['data'])}\n\n"