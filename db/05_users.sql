
-- Key 1: the READER. Only for the read tools
CREATE LOGIN betsy_reader WITH PASSWORD = '$(READER_PASSWORD)';
CREATE USER betsy_reader FOR LOGIN betsy_reader;

GRANT SELECT ON Production.Product              TO betsy_reader;
GRANT SELECT ON Production.ProductInventory     TO betsy_reader;
GRANT SELECT ON Purchasing.Vendor               TO betsy_reader;
GRANT SELECT ON Purchasing.ProductVendor        TO betsy_reader;
GRANT SELECT ON Purchasing.PurchaseOrderHeader  TO betsy_reader;
GRANT SELECT ON Purchasing.PurchaseOrderDetail  TO betsy_reader;
GRANT SELECT ON betsy.SupplierInvoice           TO betsy_reader;
GO

-- Key 2: the WRITER. Can only ADD draft orders
CREATE LOGIN betsy_writer WITH PASSWORD = '$(WRITER_PASSWORD)';
CREATE USER betsy_writer FOR LOGIN betsy_writer;

GRANT INSERT ON betsy.DraftOrder TO betsy_writer;
GO