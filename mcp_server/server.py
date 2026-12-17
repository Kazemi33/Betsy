import json
from datetime import datetime
from pathlib import Path

from mcp.server import MCPServer

import tools

# Betsy's MCP server. It runs local (stdio): the agent starts this file and talks to it
# through input/output, so there is no network port (decision log #3, option A).

APP_DIR = Path(__file__).resolve().parent.parent
LOG_FILE = APP_DIR / "logs" / "server_log.jsonl"

mcp = MCPServer("Betsy")


# My server log: every tool call with time, tool, input and result (decision log #3, must-have 4).
# Never use print() here: with stdio, everything on the screen goes to the agent and breaks the connection.
def log_call(tool, tool_input, result):
    LOG_FILE.parent.mkdir(exist_ok=True)
    line = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "tool": tool,
        "input": tool_input,
        "result": result,
    }
    with open(LOG_FILE, "a", encoding="utf8") as f:
        f.write(json.dumps(line, default=str) + "\n")


# The menu. The text under each tool is what the AI reads to decide when to use it.

@mcp.tool()
def list_low_stock_parts() -> list[dict]:
    """Find parts where the stock is below the reorder point. Read only.
    Returns per part: product_id, name, stock, reorder_point, short_by and the source table."""
    result = tools.list_low_stock_parts()
    log_call("list_low_stock_parts", {}, result)
    return result


@mcp.tool()
def get_vendors_for_part(product_id: int, needed_in_days: int | None = None) -> dict:
    """Rank the active vendors of one product with a fixed rule. Read only.
    Rule: 1. delivers in time (only checked if needed_in_days is given), 2. lowest reject rate, 3. lowest price.
    Use the first_choice from the result, do not make your own ranking.
    first_choice can be "tie" (a human must choose) or empty (nobody delivers in time, see note).
    Also returns min_order_qty and max_order_qty per vendor, and missing_data you must mention."""
    result = tools.get_vendors_for_part(product_id, needed_in_days)
    log_call("get_vendors_for_part", {"product_id": product_id, "needed_in_days": needed_in_days}, result)
    return result


@mcp.tool()
def create_draft_order(product_id: int, vendor_id: int, quantity: int, reason: str) -> dict:
    """Save a DRAFT purchase order for one product from one vendor. WRITE tool: needs human approval.
    Use the vendor_id of the first_choice from get_vendors_for_part.
    quantity must be between min_order_qty and max_order_qty of that vendor.
    reason: explain in plain words why, with the numbers from the tool results (stock, reorder point, rank).
    The price is taken from the database. The draft is not an order yet: a human approves it later.
    If created is false, tell the user the error and do not try another way around it."""
    tool_input = {"product_id": product_id, "vendor_id": vendor_id, "quantity": quantity, "reason": reason}
    result = tools.create_draft_order(product_id, vendor_id, quantity, reason)
    log_call("create_draft_order", tool_input, result)
    return result


@mcp.tool()
def check_invoices() -> dict:
    """Check all supplier invoices against the purchase orders with fixed rules IC1-IC4. Read only.
    Returns how many were checked and the flagged invoices, each with the rule, the invoice value
    and the purchase order value side by side.
    A flag means "check needed", not "wrong": never say an invoice is fraud, a human decides about payment.
    Only report what is in the result, do not flag invoices yourself."""
    result = tools.check_invoices()
    log_call("check_invoices", {}, result)
    return result


if __name__ == "__main__":
    mcp.run()
