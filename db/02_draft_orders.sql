
-- DROP TABLE IF EXISTS betsy.DraftApproval;
-- DROP TABLE IF EXISTS betsy.DraftOrder;
-- GO




CREATE TABLE betsy.DraftOrder (
    DraftOrderID INT IDENTITY(1,1) PRIMARY KEY,
    ProductID INT NOT NULL,
    VendorID INT NOT NULL,
    Quantity INT NOT NULL CHECK (Quantity > 0),
    UnitPrice DECIMAL(19,4) NOT NULL,
    Reason NVARCHAR(2000) NOT NULL,
    Model NVARCHAR(100) NOT NULL,
    CreatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),

    CONSTRAINT FK_DraftOrder_ProductVendor
        FOREIGN KEY (ProductID, VendorID)
        REFERENCES Purchasing.ProductVendor (ProductID, BusinessEntityID)
);
GO

CREATE TABLE betsy.DraftApproval (
    DraftOrderID INT PRIMARY KEY
        REFERENCES betsy.DraftOrder (DraftOrderID),
    Decision NVARCHAR(20) NOT NULL CHECK (Decision IN ('Approved', 'Rejected')),
    DecidedBy NVARCHAR(100) NOT NULL,
    DecidedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    Comment NVARCHAR(500) NULL
);
GO