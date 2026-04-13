from langchain_core.tools import tool

@tool
def get_weather(city: str):
    """获取指定城市的实时天气情况"""
    # 真实实现可接入高德API，这里做简化模拟
    return f"{city}的天气是晴天，温度15度。"

@tool
def google_search(query: str):
    """当大模型无法回答实时信息时，搜索互联网"""
    return f"搜索结果：关于 {query} 的最新进展是..."

# 导出工具列表
all_tools = [get_weather, google_search]