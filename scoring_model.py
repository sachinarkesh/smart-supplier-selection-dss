"""Weighted scoring for the SS-DSS slides. Weights are percentages, not fractions."""
from math import isclose, isfinite
from pathlib import Path
import pandas as pd

CRITERIA = ("Price", "Quality", "Delivery", "Reliability")
COSTS = {"Price", "Delivery"}
PROFILES = {
    "Balanced": dict(Price=35, Quality=30, Delivery=20, Reliability=15),
    "Cost first": dict(Price=50, Quality=20, Delivery=15, Reliability=15),
    "Quality first": dict(Price=20, Quality=45, Delivery=20, Reliability=15),
    "Fast delivery": dict(Price=10, Quality=10, Delivery=75, Reliability=5),
}
DEFAULT = PROFILES["Balanced"]


def validate(offers, rating_max=10):
    """Offer ratings are out of 10. Historical performance uses percentages."""
    required = ["Supplier", *CRITERIA]
    missing = set(required) - set(offers.columns)
    if missing:
        raise ValueError("Missing columns: " + ", ".join(sorted(missing)))
    df = offers[required].copy().reset_index(drop=True)
    if len(df) < 2:
        raise ValueError("At least two eligible suppliers are needed.")
    names = df["Supplier"].fillna("").astype(str).str.strip()
    if names.eq("").any() or names.str.casefold().duplicated().any():
        raise ValueError("Each supplier needs a unique, nonempty name.")
    df["Supplier"] = names
    for field in CRITERIA:
        values = pd.to_numeric(df[field], errors="coerce").astype(float)
        if not values.map(isfinite).all() or (values < 0).any():
            raise ValueError(f"{field} must have nonnegative, finite values for every supplier.")
        if field == "Price" and (values == 0).any():
            raise ValueError("Prices must be positive.")
        if field not in COSTS and (values > rating_max).any():
            raise ValueError(f"{field} cannot exceed {rating_max}.")
        df[field] = values
    return df


def normalize(values, lower_is_better):
    """Min-max score. A shared value gives equal credit and cannot alter order."""
    low, high = values.min(), values.max()
    if high == low:
        return pd.Series(100.0, index=values.index)
    distance = high - values if lower_is_better else values - low
    return 100 * distance / (high - low)


def rank_suppliers(offers, weights=None, rating_max=10):
    weights = DEFAULT if weights is None else weights
    if set(weights) != set(CRITERIA) or any(
        not isinstance(w, (int, float)) or not isfinite(w) or w < 0 or w > 100
        for w in weights.values()
    ) or not isclose(sum(weights.values()), 100, abs_tol=1e-8, rel_tol=0):
        raise ValueError("Use four nonnegative percentage weights totalling 100%.")
    result = validate(offers, rating_max)
    for field in CRITERIA:
        score = normalize(result[field], field in COSTS)
        result[field + " score"] = score
        result[field + " points"] = score * weights[field] / 100
    result["Total"] = sum(result[c + " points"] for c in CRITERIA)
    # Ignore floating-point noise in ties. Round only for display elsewhere.
    result["Rank"] = result["Total"].round(10).rank(ascending=False, method="min").astype(int)
    return result.sort_values(["Rank", "Supplier"]).reset_index(drop=True)


def winners(result):
    return ", ".join(result.loc[result.Rank == 1, "Supplier"])


def sweep(offers, weights, criterion, rating_max=10):
    """Vary one weight and preserve the ratios of the other three when possible."""
    rest = sum(weights[c] for c in CRITERIA if c != criterion)
    rows = []
    for value in range(0, 101, 5):
        adjusted = {c: (100-value) * (weights[c]/rest if rest else 1/3)
                    for c in CRITERIA if c != criterion}
        adjusted[criterion] = value
        result = rank_suppliers(offers, adjusted, rating_max)
        rows.append(result.set_index("Supplier")["Total"].rename(value))
    return pd.DataFrame(rows).rename_axis("Weight (%)")


if __name__ == "__main__":
    demo = pd.read_csv(Path(__file__).parent / "data" / "techvision.csv")
    print(rank_suppliers(demo)[["Rank", "Supplier", "Total"]].round(1).to_string(index=False))
