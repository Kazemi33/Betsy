import asyncio
import json
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

# Test tool 3 (create_draft_order) through the MCP server, without the AI.
# 3 bad drafts must be refused, 1 good draft is saved in betsy.DraftOrder.
#     python tests/try_draft_order.py
# Careful: every run saves 1 new draft.

APP_DIR = Path(__file__).resolve().parent.parent
server = StdioServerParameters(
    command=sys.executable,
    args=[str(APP_DIR / "mcp_server" / "server.py")],
    env={"BETSY_MODEL": "manual test"},
)

tests = [
    ("wrong pair: hex nut from the saddle shop",
     {"product_id": 386, "vendor_id": 1696, "quantity": 5, "reason": "test"}, False),
    ("too many: Cruger sells max 5",
     {"product_id": 386, "vendor_id": 1536, "quantity": 25, "reason": "test"}, False),
    ("no reason",
     {"product_id": 386, "vendor_id": 1536, "quantity": 5, "reason": ""}, False),
    ("good draft: 5 hex nuts from Cruger",
     {"product_id": 386, "vendor_id": 1536, "quantity": 5,
      "reason": "Stock 725 is below reorder point 750. Cruger is rank 1: 15 days, 0.0% rejected, 43.28."}, True),
]


async def main():
    async with Client(server) as client:
        for name, tool_input, should_create in tests:
            result = await client.call_tool("create_draft_order", tool_input)
            answer = json.loads(result.content[0].text)
            ok = "PASS" if answer["created"] == should_create else "FAIL"
            print(f"{ok}  {name}")
            print("      ", answer.get("error") or f"draft {answer['draft_order_id']}: {answer['label']} total {answer['total']}")


asyncio.run(main())
