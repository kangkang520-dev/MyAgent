import json, threading
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, ToolMessage
import dotenv
dotenv.load_dotenv()

class MiniAgent:
    def __init__(self, tools, queue_manager):
        # 开启 streaming=True 是流式的关键
        self.llm = ChatOpenAI(model="gpt-4o-mini", streaming=True, temperature=0)
        self.tools = {t.name: t for t in tools}
        self.llm_with_tools = self.llm.bind_tools(tools)
        self.qm = queue_manager

    def run(self, user_query: str, images: list = None): # 新增 images 参数
        def _process():
            try:
                # 1. 核心修改：构建多模态消息内容
                if not images:
                    # 普通文本模式
                    content = user_query
                else:
                    # 多模态模式 (文字 + 图片)
                    content = [{"type": "text", "text": user_query or "请描述这张图片"}]
                    for img_b64 in images:
                        content.append({
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}
                        })
                messages = [HumanMessage(content=content)]
                response = self.llm_with_tools.invoke(messages)
                
                # 2. 第二步：处理工具调用
                if response.tool_calls:
                    # 先把 AI 决定调工具的这条原始消息存入历史
                    messages.append(response) 
                    
                    for tool_call in response.tool_calls:
                        self.qm.publish("agent_thought", f"正在调用工具: {tool_call['name']}...")
                        
                        # 执行真实工具逻辑
                        tool_output = self.tools[tool_call["name"]].invoke(tool_call["args"])
                        
                        # 发布动作执行完毕事件
                        self.qm.publish("agent_action", f"工具 {tool_call['name']} 返回结果")
                        
                        # 核心修正：紧接着 AI 消息后面添加 Tool 消息
                        messages.append(ToolMessage(
                            content=json.dumps(tool_output, ensure_ascii=False), 
                            tool_call_id=tool_call["id"]
                        ))
                    
                    # 3. 第三步：带上完整的 [AI请求, 工具结果...] 再次询问
                    for chunk in self.llm.stream(messages):
                        if chunk.content:
                            self.qm.publish("agent_message", chunk.content)
                else:
                    # 没有工具调用，直接输出内容
                    for chunk in self.llm.stream(messages):
                        if chunk.content:
                            self.qm.publish("agent_message", chunk.content)
            
            except Exception as e:
                self.qm.publish("agent_message", f"\n❌ 发生错误: {str(e)}")
            finally:
                self.qm.publish("agent_end", None)

        threading.Thread(target=_process).start()