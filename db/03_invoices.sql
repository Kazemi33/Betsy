
-- Invoices from suppliers. Betsy checks these against the orders
CREATE TABLE betsy.SupplierInvoice (
    InvoiceID       INT IDENTITY(1,1) PRIMARY KEY,
    VendorID        INT NOT NULL,
    InvoiceNumber   NVARCHAR(30) NOT NULL,
    PurchaseOrderID INT NOT NULL,
    InvoiceDate     DATE NOT NULL,
    Amount          DECIMAL(19,4) NOT NULL CHECK (Amount > 0)
);
GO

-- The answer key for my test. Betsy may never see this
CREATE TABLE testkey.InvoiceAnswerKey (
    InvoiceID    INT PRIMARY KEY
        REFERENCES betsy.SupplierInvoice (InvoiceID),
    ExpectedFlag NVARCHAR(50) NULL,
    Note         NVARCHAR(300) NOT NULL
);
GO