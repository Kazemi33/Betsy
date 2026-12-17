import asyncio
import json
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

# Test the MCP server without the AI: start server.py, read the menu and press one button.
#     python tests/try_server.py

APP_DIR = Path(__file__).resolve().parent.parent

# start the server with the same Python (the one in .venv)
server = StdioServerParameters(command=sys.executable, args=[str(APP_DIR / "mcp_server" / "server.py")])


async def main():
    async with Client(server) as client:
        menu = await client.list_tools()
        print("Tools on the menu:")
        for tool in menu.tools:
            print("-", tool.name)

        print("\nCalling list_low_stock_parts ...")
        result = await client.call_tool("list_low_stock_parts", {})
        # the server sends one block per part
        for block in result.content:
            print(block.text.replace("\n", " "))

        # my 3 scenarios with the right answer I worked out by hand
        scenarios = [
            ({"product_id": 386}, "Cruger Bike Company"),
            ({"product_id": 910}, "Hybrid Bicycle Center"),
            ({"product_id": 910, "needed_in_days": 17}, "Chicago City Saddles"),
        ]
        for tool_input, expected in scenarios:
            print("\nCalling get_vendors_for_part", tool_input, "...")
            result = await client.call_tool("get_vendors_for_part", tool_input)
            answer = json.loads(result.content[0].text)
            for v in answer["vendors"]:
                print(f"   {v['rank']}. {v['name']}  {v['lead_time_days']} days  {v['reject_rate_pct']}%  {v['price']}")
            ok = "PASS" if answer["first_choice"] == expected else "FAIL"
            print(f"   first choice: {answer['first_choice']}  (expected {expected})  {ok}")


asyncio.run(main())
