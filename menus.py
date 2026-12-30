import asyncio
from mcp import Client
import os

URL = os.getenv("MENU_MCP_URL", "http://127.0.0.1:8100/mcp")

async def _call(tool, args, timeout=10):
    async with Client(URL, read_timeout_seconds=timeout) as client:
        result = await client.call_tool(tool, args)
    if result.is_error:
        raise RuntimeError(result.content[0].text)
    return result.structured_content

def menu_restaurants(area=None):
    return asyncio.run(_call("list_restaurants", {"area": area}))["result"]

def  search_food(question, area=None, type=None):
    return asyncio.run(_call("search_menus", {"question": question , "area":area, "type":type}))["result"]

def save_dishes(restaurant , area , type, dishes):
    return asyncio.run(_call("add_dishes", {"restaurant": restaurant , "area":area, "type":type , "dishes": dishes} , timeout=90))


async def _get_tools():
    async with Client(URL, read_timeout_seconds=10) as client:
        result=await client.list_tools()
        tools=[]
        for t in result.tools:
            if t.name == "search_menus":
                tools.append({"name": t.name, "description": t.description, "parameters": t.input_schema})
        return tools

def get_tools():
    return asyncio.run(_get_tools())

if __name__ == "__main__":
    #print(search_food("ψάρι", "λαγκαδα"))
    print(get_tools())