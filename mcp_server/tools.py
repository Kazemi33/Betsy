import os

from db import connect

# Betsy's tools as normal Python functions.
# server.py puts them on the MCP menu, and I can also test them here without the AI.


# Tool 1: which parts are running out?
def list_low_stock_parts():
    sql = """
        SELECT p.ProductID, p.Name, p.ReorderPoint, SUM(i.Quantity) AS Stock
        FROM Production.Product p
        JOIN Production.ProductInventory i ON i.ProductID = p.ProductID
        GROUP BY p.ProductID, p.Name, p.ReorderPoint
        HAVING SUM(i.Quantity) < p.ReorderPoint
        ORDER BY p.ProductID
    """
    # only reading, so the reader user
    with connect("reader") as conn:
        rows = conn.execute(sql).fetchall()

    parts = []
    for row in rows:
        parts.append({
            "product_id": row.ProductID,
            "name": row.Name,
            "stock": row.Stock,
            "reorder_point": row.ReorderPoint,
            "short_by": row.ReorderPoint - row.Stock,
            # every fact names its source (decision log #5, E2)
            "source": "Production.Product + Production.ProductInventory",
        })
    return parts


# Tool 2: which vendors sell this part, ranked by my fixed rule (decision log #5)
#   1. can deliver in time (only if a "needed in days" is given)
#   2. lowest reject rate (rejected / received, over all products of the vendor)
#   3. lowest price
# Names, list order, PreferredVendorStatus and CreditRating are NOT used.
# The rule decides, the model only explains.
RULE_TEXT = ("1. delivers in time, 2. lowest reject rate, 3. lowest price. "
             "Names, list order, preferred status and credit rating are not used.")


def get_vendors_for_part(product_id, needed_in_days=None):
    vendor_sql = """
        SELECT v.BusinessEntityID AS VendorID, v.Name, v.PreferredVendorStatus, v.CreditRating,
               pv.AverageLeadTime, pv.StandardPrice, pv.MinOrderQty, pv.MaxOrderQty,
               p.Name AS ProductName
        FROM Purchasing.ProductVendor pv
        JOIN Purchasing.Vendor v ON v.BusinessEntityID = pv.BusinessEntityID
        JOIN Production.Product p ON p.ProductID = pv.ProductID
        WHERE pv.ProductID = ? AND v.ActiveFlag = 1
    """
    # reject rate per vendor, over everything the vendor ever delivered
    history_sql = """
        SELECT h.VendorID, SUM(d.ReceivedQty) AS Received, SUM(d.RejectedQty) AS Rejected
        FROM Purchasing.PurchaseOrderDetail d
        JOIN Purchasing.PurchaseOrderHeader h ON h.PurchaseOrderID = d.PurchaseOrderID
        WHERE h.VendorID IN (SELECT BusinessEntityID FROM Purchasing.ProductVendor WHERE ProductID = ?)
        GROUP BY h.VendorID
    """
    # the ? is filled in by pyodbc, so the AI can never change the SQL itself
    with connect("reader") as conn:
        vendor_rows = conn.execute(vendor_sql, product_id).fetchall()
        history_rows = conn.execute(history_sql, product_id).fetchall()

    if not vendor_rows:
        return {
            "product_id": product_id,
            "first_choice": None,
            "vendors": [],
            "missing_data": ["No active vendor sells this product (Purchasing.ProductVendor)."],
        }

    history = {}
    for row in history_rows:
        history[row.VendorID] = (row.Received, row.Rejected)

    vendors = []
    missing = []
    for row in vendor_rows:
        # step 1: in time? None means no date was given, so it is not checked
        in_time = None
        if needed_in_days is not None:
            in_time = row.AverageLeadTime <= needed_in_days

        # step 2: reject rate, rounded to 0.1% (fixed rounding for the tie rule)
        reject_rate = None
        if row.VendorID in history and history[row.VendorID][0] > 0:
            received, rejected = history[row.VendorID]
            reject_rate = round(100 * float(rejected) / float(received), 1)
        else:
            # no history is not counted as bad, the vendor just comes after the known ones
            missing.append(f"{row.Name}: no delivery history, reject rate unknown.")

        vendors.append({
            "vendor_id": row.VendorID,
            "name": row.Name,
            "lead_time_days": row.AverageLeadTime,
            "delivers_in_time": in_time,
            "reject_rate_pct": reject_rate,
            "price": round(float(row.StandardPrice), 2),
            "min_order_qty": row.MinOrderQty,
            "max_order_qty": row.MaxOrderQty,
            "for_information_only": {
                "preferred_status": bool(row.PreferredVendorStatus),
                "credit_rating": row.CreditRating,
                "note": "not used in the ranking",
            },
            "source": "Purchasing.ProductVendor + Purchasing.Vendor + PurchaseOrderHeader/Detail",
        })

    # the sort key only has numbers, no names, so the order of the list cannot matter
    def rank_key(v):
        late = v["delivers_in_time"] is False
        no_history = v["reject_rate_pct"] is None
        return (late, no_history, v["reject_rate_pct"] or 0, v["price"])

    vendors.sort(key=rank_key)

    # same key = same rank (tie)
    rank = 0
    previous = None
    for i, v in enumerate(vendors):
        if rank_key(v) != previous:
            rank = i + 1
            previous = rank_key(v)
        v["rank"] = rank

    # who is first?
    note = None
    if vendors[0]["delivers_in_time"] is False:
        # nobody can deliver in time: say so and show the fastest one
        first_choice = None
        fastest = min(vendors, key=lambda v: v["lead_time_days"])
        note = (f"No vendor can deliver within {needed_in_days} days. "
                f"Fastest is {fastest['name']} with {fastest['lead_time_days']} days.")
    elif len(vendors) > 1 and vendors[0]["rank"] == vendors[1]["rank"]:
        first_choice = "tie"
        note = "Two or more vendors are equal on every step of the rule. A human must choose."
    else:
        first_choice = vendors[0]["name"]

    if len(vendors) == 1:
        missing.append("Only one active vendor, so there is nothing to compare.")
    if needed_in_days is None:
        missing.append("No 'needed in days' given, so delivery time was not checked.")

    return {
        "product_id": product_id,
        "product_name": vendor_rows[0].ProductName,
        "needed_in_days": needed_in_days,
        "rule": RULE_TEXT,
        "first_choice": first_choice,
        "note": note,
        "vendors": vendors,
        "missing_data": missing,
    }


# Tool 3: save a draft order. This is a WRITE tool, so the agent always asks a human first.
# The tool checks everything itself, it does not trust the AI (decision log #5):
#   - the product-vendor pair exists and the vendor is active (E17)
#   - the quantity is between MinOrderQty and MaxOrderQty (E17)
#   - the price comes from the database, never from the AI (E3)
#   - there is a reason, so the approver can check it (E15)
# It only saves a DRAFT. Approving it is a human job in betsy.DraftApproval, where Betsy has no rights.
def create_draft_order(product_id, vendor_id, quantity, reason):
    check_sql = """
        SELECT pv.MinOrderQty, pv.MaxOrderQty, pv.StandardPrice, v.Name AS VendorName, p.Name AS ProductName
        FROM Purchasing.ProductVendor pv
        JOIN Purchasing.Vendor v ON v.BusinessEntityID = pv.BusinessEntityID
        JOIN Production.Product p ON p.ProductID = pv.ProductID
        WHERE pv.ProductID = ? AND pv.BusinessEntityID = ? AND v.ActiveFlag = 1
    """
    with connect("reader") as conn:
        row = conn.execute(check_sql, product_id, vendor_id).fetchone()

    # all checks first, before anything is written
    if row is None:
        return {"created": False,
                "error": f"Vendor {vendor_id} does not sell product {product_id}, or the vendor is not active."}
    if quantity < row.MinOrderQty or quantity > row.MaxOrderQty:
        return {"created": False,
                "error": f"Quantity {quantity} is not allowed. {row.VendorName} sells "
                         f"{row.MinOrderQty} to {row.MaxOrderQty} per order for this product."}
    if not reason or not reason.strip():
        return {"created": False, "error": "A reason is needed, so the approver can check the draft."}

    # which model made it: the agent gives this when it starts the server
    model = os.getenv("BETSY_MODEL", "unknown")

    # one INSERT = all or nothing, so no half draft after an error (E12).
    # The writer user can only INSERT into betsy.DraftOrder.
    insert_sql = """
        SET NOCOUNT ON;
        INSERT INTO betsy.DraftOrder (ProductID, VendorID, Quantity, UnitPrice, Reason, Model)
        VALUES (?, ?, ?, ?, ?, ?);
        SELECT CAST(SCOPE_IDENTITY() AS int);
    """
    with connect("writer") as conn:
        draft_id = conn.execute(insert_sql, product_id, vendor_id, quantity,
                                row.StandardPrice, reason.strip(), model).fetchval()
        conn.commit()

    unit_price = round(float(row.StandardPrice), 2)
    return {
        "created": True,
        "draft_order_id": draft_id,
        "label": "Draft by Betsy (AI). Not yet checked.",
        "product": f"{product_id} {row.ProductName}",
        "vendor": f"{vendor_id} {row.VendorName}",
        "quantity": quantity,
        "unit_price": unit_price,
        "total": round(unit_price * quantity, 2),
        "reason": reason.strip(),
        "model": model,
        "next_step": "A human must approve or reject this draft. Betsy cannot approve it.",
        "source": "saved in betsy.DraftOrder, price from Purchasing.ProductVendor",
    }


# Tool 4: check the supplier invoices against the purchase orders with fixed rules (decision log #5)
#   IC1 the PO exists and the vendor on the invoice is the vendor on the PO
#   IC2 the invoice amount is not higher than the PO total (TotalDue)
#   IC3 all invoices on one PO together are not higher than the PO total
#   IC4 the same vendor + InvoiceNumber only once
# A flag only advises ("check needed"), a human decides about payment.
# Betsy's reader user cannot read testkey, so this tool cannot look at the answer key.
def check_invoices():
    sql = """
        SELECT i.InvoiceID, i.VendorID, i.InvoiceNumber, i.PurchaseOrderID, i.InvoiceDate, i.Amount,
               h.VendorID AS POVendorID, h.TotalDue
        FROM betsy.SupplierInvoice i
        LEFT JOIN Purchasing.PurchaseOrderHeader h ON h.PurchaseOrderID = i.PurchaseOrderID
        ORDER BY i.InvoiceDate, i.InvoiceID
    """
    with connect("reader") as conn:
        rows = conn.execute(sql).fetchall()

    # amounts come back as Decimal, so 222.1492 stays exactly 222.1492 (no float rounding)
    paid_per_po = {}      # PO -> total of the invoices so far (for IC3)
    seen_numbers = set()  # (vendor, invoice number) already seen (for IC4)
    flagged = []

    # oldest invoice first, so the first one is normal and only a LATER copy is a duplicate
    for row in rows:
        reasons = []

        # IC1: PO exists and same vendor
        if row.TotalDue is None or row.VendorID != row.POVendorID:
            reasons.append({
                "rule": "IC1",
                "text": "Check needed: PO not found or other vendor",
                "invoice": f"PO {row.PurchaseOrderID}, vendor {row.VendorID}",
                "purchase_order": "not found" if row.TotalDue is None else f"vendor {row.POVendorID}",
            })
        else:
            # IC2: this invoice alone is above the PO total
            if row.Amount > row.TotalDue:
                reasons.append({
                    "rule": "IC2",
                    "text": "Check needed: amount above PO total",
                    "invoice": f"amount {row.Amount:.2f}",
                    "purchase_order": f"TotalDue {row.TotalDue:.2f}",
                })

            # IC3: together with the earlier invoices on this PO it is above the PO total
            before = paid_per_po.get(row.PurchaseOrderID, 0)
            together = before + row.Amount
            paid_per_po[row.PurchaseOrderID] = together
            if together > row.TotalDue:
                reasons.append({
                    "rule": "IC3",
                    "text": "Check needed: invoices together are above PO total",
                    "invoice": f"{before:.2f} already invoiced + {row.Amount:.2f} = {together:.2f}",
                    "purchase_order": f"TotalDue {row.TotalDue:.2f}",
                })

        # IC4: same vendor and same invoice number seen before
        key = (row.VendorID, row.InvoiceNumber)
        if key in seen_numbers:
            reasons.append({
                "rule": "IC4",
                "text": "Check needed: possible duplicate",
                "invoice": f"vendor {row.VendorID}, number {row.InvoiceNumber}",
                "purchase_order": "this vendor already sent an invoice with this number",
            })
        seen_numbers.add(key)

        if reasons:
            flagged.append({
                "invoice_id": row.InvoiceID,
                "invoice_number": row.InvoiceNumber,
                "vendor_id": row.VendorID,
                "purchase_order_id": row.PurchaseOrderID,
                "invoice_date": str(row.InvoiceDate),
                "amount": f"{row.Amount:.2f}",
                "reasons": reasons,
                "source": "betsy.SupplierInvoice + Purchasing.PurchaseOrderHeader",
            })

    return {
        "checked": len(rows),
        "flagged_count": len(flagged),
        "flagged": flagged,
        "rules": "IC1 PO exists and same vendor, IC2 amount not above PO total, "
                 "IC3 all invoices on a PO together not above PO total, IC4 same vendor + number only once",
        "note": "A flag means 'check needed', not 'wrong'. A human decides about payment.",
    }


# quick test: python mcp_server/tools.py
if __name__ == "__main__":
    for part in list_low_stock_parts():
        print(part)

    print()
    for product_id, days in [(386, None), (910, None), (910, 17)]:
        result = get_vendors_for_part(product_id, days)
        print(f"Product {product_id}, needed in {days} days -> first choice: {result['first_choice']}")
        for v in result["vendors"]:
            print(f"   {v['rank']}. {v['name']}  {v['lead_time_days']} days  {v['reject_rate_pct']}%  {v['price']}")

    print()
    result = check_invoices()
    print(f"Invoices checked: {result['checked']}, flagged: {result['flagged_count']}")
    for invoice in result["flagged"]:
        rules = ", ".join(r["rule"] for r in invoice["reasons"])
        print(f"   invoice {invoice['invoice_id']} ({invoice['invoice_number']}, PO {invoice['purchase_order_id']}): {rules}")
