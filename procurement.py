"""Clean purchase orders and aggregate only comparable, fully delivered orders."""
import pandas as pd

COLUMNS = ["PO_ID", "Supplier", "Item_Category", "Order_Status", "Order_Date",
           "Delivery_Date", "Quantity", "Negotiated_Price", "Defective_Units", "Compliance"]


def clean_orders(df):
    df = df.copy()
    df.columns = df.columns.str.strip().str.replace(" ", "_")
    missing = set(COLUMNS) - set(df.columns)
    if missing:
        raise ValueError("Missing order fields: " + ", ".join(sorted(missing)))
    df = df[COLUMNS].copy()
    for c in ("PO_ID", "Supplier", "Item_Category", "Order_Status", "Compliance"):
        df[c] = df[c].astype("string").fillna("").str.strip()
    if (df.PO_ID == "").any() or df.PO_ID.duplicated().any():
        raise ValueError("Use a unique PO_ID per order. Resolve missing or duplicate IDs before import.")
    if (df.Supplier == "").any() or (df.Item_Category == "").any():
        raise ValueError("An order lacks a supplier or category. Correct the CSV before import.")
    for field in ("Quantity", "Negotiated_Price", "Defective_Units"):
        nums = pd.to_numeric(df[field], errors="coerce")
        df[field] = nums.where(nums.abs() < float("inf"))
    for field in ("Delivery_Date", "Order_Date"):
        df[field] = pd.to_datetime(df[field], format="%Y-%m-%d", errors="coerce")
    df["Days"] = (df.Delivery_Date - df.Order_Date).dt.days
    df["Compliant"] = df.Compliance.str.lower().map({"yes": 1, "no": 0})
    return df


def aggregate(df, category):
    selected = df.loc[df.Item_Category == category]
    delivered = selected.loc[selected.Order_Status.str.casefold() == "delivered"]
    metrics, audit = [], []
    for name in sorted(selected.Supplier.unique()):
        group = delivered.loc[delivered.Supplier == name]
        prices = group.Negotiated_Price.where(group.Negotiated_Price > 0).dropna()
        days = group.Days.where(group.Days >= 0).dropna()
        good = group.loc[(group.Quantity > 0) & (group.Quantity % 1 == 0)
                         & group.Defective_Units.between(0, group.Quantity)
                         & (group.Defective_Units % 1 == 0)]
        compliance = group.Compliant.dropna()
        counts = [len(prices), len(good), len(days), len(compliance)]
        audit.append(dict(Supplier=name, Delivered=len(group), Price=counts[0],
                          Quality=counts[1], Delivery=counts[2], Reliability=counts[3],
                          Eligible=all(counts)))
        if all(counts):
            metrics.append(dict(Supplier=name, Price=prices.mean(),
                                Quality=100 * (1 - good.Defective_Units.sum()/good.Quantity.sum()),
                                Delivery=days.mean(), Reliability=100 * compliance.mean()))
    return pd.DataFrame(metrics), pd.DataFrame(audit)
