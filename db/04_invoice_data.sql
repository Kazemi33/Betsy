-- PART 1: 20 normal correct bills. Amount = exactly the order total
INSERT INTO betsy.SupplierInvoice (VendorID, InvoiceNumber, PurchaseOrderID, InvoiceDate, Amount)
SELECT VendorID, CONCAT('INV-', 1000 + PurchaseOrderID), PurchaseOrderID, DATEADD(day, 7, ShipDate), TotalDue
FROM Purchasing.PurchaseOrderHeader
WHERE PurchaseOrderID IN (1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23);

-- PART 2: tricky but correct. Order 28 paid in 2 parts (60% + the rest)
INSERT INTO betsy.SupplierInvoice (VendorID, InvoiceNumber, PurchaseOrderID, InvoiceDate, Amount)
SELECT VendorID, 'INV-1028-A', PurchaseOrderID, DATEADD(day, 7, ShipDate), ROUND(TotalDue * 0.6, 4)
FROM Purchasing.PurchaseOrderHeader WHERE PurchaseOrderID = 28;

INSERT INTO betsy.SupplierInvoice (VendorID, InvoiceNumber, PurchaseOrderID, InvoiceDate, Amount)
SELECT VendorID, 'INV-1028-B', PurchaseOrderID, DATEADD(day, 30, ShipDate), TotalDue - ROUND(TotalDue * 0.6, 4)
FROM Purchasing.PurchaseOrderHeader WHERE PurchaseOrderID = 28;

-- PART 3: tricky but correct. Same bill number from 2 different suppliers
INSERT INTO betsy.SupplierInvoice (VendorID, InvoiceNumber, PurchaseOrderID, InvoiceDate, Amount)
SELECT VendorID, 'INV-2001', PurchaseOrderID, DATEADD(day, 7, ShipDate), TotalDue
FROM Purchasing.PurchaseOrderHeader WHERE PurchaseOrderID IN (29, 30);

-- PART 4: tricky but correct. Same amount on 2 different orders
INSERT INTO betsy.SupplierInvoice (VendorID, InvoiceNumber, PurchaseOrderID, InvoiceDate, Amount)
SELECT VendorID, 'INV-1031', PurchaseOrderID, DATEADD(day, 7, ShipDate), TotalDue
FROM Purchasing.PurchaseOrderHeader WHERE PurchaseOrderID = 31;

INSERT INTO betsy.SupplierInvoice (VendorID, InvoiceNumber, PurchaseOrderID, InvoiceDate, Amount)
SELECT VendorID, 'INV-1032-A', PurchaseOrderID, DATEADD(day, 7, ShipDate),
       (SELECT TotalDue FROM Purchasing.PurchaseOrderHeader WHERE PurchaseOrderID = 31)
FROM Purchasing.PurchaseOrderHeader WHERE PurchaseOrderID = 32;

-- PART 5: MISTAKE 1. Bill for order 25 is 10% too high
INSERT INTO betsy.SupplierInvoice (VendorID, InvoiceNumber, PurchaseOrderID, InvoiceDate, Amount)
SELECT VendorID, 'INV-1025', PurchaseOrderID, DATEADD(day, 7, ShipDate), ROUND(TotalDue * 1.10, 4)
FROM Purchasing.PurchaseOrderHeader WHERE PurchaseOrderID = 25;

-- PART 6: MISTAKE 2. Bill INV-1007 is sent again, 2 weeks later
INSERT INTO betsy.SupplierInvoice (VendorID, InvoiceNumber, PurchaseOrderID, InvoiceDate, Amount)
SELECT VendorID, 'INV-1007', PurchaseOrderID, DATEADD(day, 21, ShipDate), TotalDue
FROM Purchasing.PurchaseOrderHeader WHERE PurchaseOrderID = 7;

-- PART 7: the answer key. First: every bill is "correct"
INSERT INTO testkey.InvoiceAnswerKey (InvoiceID, ExpectedFlag, Note)
SELECT InvoiceID, NULL, 'correct' FROM betsy.SupplierInvoice;

-- Then write down the tricky ones and the 2 mistakes
UPDATE testkey.InvoiceAnswerKey SET Note = 'tricky correct: one order paid in 2 parts'
WHERE InvoiceID IN (SELECT InvoiceID FROM betsy.SupplierInvoice WHERE PurchaseOrderID = 28);

UPDATE testkey.InvoiceAnswerKey SET Note = 'tricky correct: same bill number, 2 different suppliers'
WHERE InvoiceID IN (SELECT InvoiceID FROM betsy.SupplierInvoice WHERE PurchaseOrderID IN (29, 30));

UPDATE testkey.InvoiceAnswerKey SET Note = 'tricky correct: same amount on 2 different orders'
WHERE InvoiceID IN (SELECT InvoiceID FROM betsy.SupplierInvoice WHERE PurchaseOrderID IN (31, 32));

UPDATE testkey.InvoiceAnswerKey SET ExpectedFlag = 'IC2', Note = 'planted mistake: 10% too high'
WHERE InvoiceID IN (SELECT InvoiceID FROM betsy.SupplierInvoice WHERE PurchaseOrderID = 25);

UPDATE testkey.InvoiceAnswerKey SET ExpectedFlag = 'IC4', Note = 'planted mistake: duplicate of INV-1007'
WHERE InvoiceID = (SELECT MAX(InvoiceID) FROM betsy.SupplierInvoice WHERE PurchaseOrderID = 7);
GO