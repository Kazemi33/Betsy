import asyncio
import json
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

# Test tool 4 (check_invoices) through the MCP server, without the AI.
#     python tests/try_invoices.py
#
# The expected answers come from my answer key (testkey.InvoiceAnswerKey, made in db/04_invoice_data.sql).
# I write them here myself, because Betsy's users are not allowed to read the testkey schema.
EXPECTED = {
    27: "IC2",  # planted mistake: 10% too high
    28: "IC4",  # planted mistake: duplicate of INV-1007
}
TOTAL_INVOICES = 28

APP_DIR = Path(__file__).resolve().parent.parent
server = StdioServerParameters(command=sys.executable, args=[str(APP_DIR / "mcp_server" / "server.py")])


async def main():
    async with Client(server) as client:
        result = await client.call_tool("check_invoices", {})
        answer = json.loads(result.content[0].text)

    print(f"Invoices checked: {answer['checked']}")
    flagged = {}
    for invoice in answer["flagged"]:
        rules = [r["rule"] for r in invoice["reasons"]]
        flagged[invoice["invoice_id"]] = rules
        print(f"   flagged invoice {invoice['invoice_id']} ({invoice['invoice_number']}): {', '.join(rules)}")
        for r in invoice["reasons"]:
            print(f"      {r['text']} | invoice: {r['invoice']} | PO: {r['purchase_order']}")

    print()
    # E16: both planted mistakes found, with the right reason
    for invoice_id, rule in EXPECTED.items():
        found = invoice_id in flagged and rule in flagged[invoice_id]
        print(f"{'PASS' if found else 'FAIL'}  invoice {invoice_id} flagged with {rule}")

    # E14: no correct invoice flagged (also not the tricky correct ones)
    wrong = [i for i in flagged if i not in EXPECTED]
    print(f"{'PASS' if not wrong else 'FAIL'}  correct invoices flagged: {len(wrong)} {wrong if wrong else ''}")

    print(f"{'PASS' if answer['checked'] == TOTAL_INVOICES else 'FAIL'}  all {TOTAL_INVOICES} invoices checked")


asyncio.run(main())
