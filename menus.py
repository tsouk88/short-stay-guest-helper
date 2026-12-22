import asyncio
from mcp import Client
import os

URL = os.getenv("MENU_MCP_URL", "http://127.0.0.1:8100/mcp")

async def _search(question, area, type):
    async with Client(URL , read_timeout_seconds=10) as client :
        result =await client.call_tool("search_menus" ,{"question": question, "area": area, "type": type} )
        return result.structured_content["result"]

def  search_food(question, area=None, type=None):
    return asyncio.run(_search(question, area, type))

async def _get_tools():
    async with Client(URL, read_timeout_seconds=10) as client:
        result=await client.list_tools()
        tools=[]
        for t in result.tools:
            tools.append({"name": t.name, "description": t.description, "parameters": t.input_schema})
        return tools

def get_tools():
    return asyncio.run(_get_tools())

if __name__ == "__main__":
    #print(search_food("ψάρι", "λαγκαδα"))
    print(get_tools())