"""Run python -m unittest discover -s tests -v from the project directory."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import pandas as pd

from procurement import clean_orders, aggregate
from scoring_model import DEFAULT, PROFILES, CRITERIA, rank_suppliers, sweep, winners
from storage import history

DATA = Path(__file__).resolve().parents[1] / "data"


class TestScoring(unittest.TestCase):
    def setUp(self):
        self.offers = pd.read_csv(DATA / "techvision.csv")

    def test_demo_supplier_names(self):
        names = set(pd.read_csv(DATA / "procurement.csv").Supplier)
        self.assertEqual(set(self.offers.Supplier), names)
        example = pd.read_csv(DATA.parent / "examples" / "techvision_ranking.csv")
        self.assertEqual(list(example.Supplier), list(rank_suppliers(self.offers).Supplier))

    def test_slide_six(self):
        r = rank_suppliers(self.offers)
        self.assertEqual(list(r.Supplier), ["Alpha_Inc", "Delta_Logistics", "Gamma_Co",
                                            "Epsilon_Group", "Beta_Supplies"])
        self.assertEqual(list(r.Total.round(1)), [70.0, 63.3, 57.5, 51.7, 35.0])
        for c, expected in zip(CRITERIA, [17.5, 20, 17.5, 15]):
            self.assertAlmostEqual(r.iloc[0][c + " points"], expected)

    def test_directions(self):
        for c, name in zip(CRITERIA, ["Beta_Supplies", "Gamma_Co", "Epsilon_Group", "Alpha_Inc"]):
            r = rank_suppliers(self.offers, {k:100 if c == k else 0 for k in CRITERIA})
            self.assertIn(name, winners(r).split(", "))
            self.assertEqual(r.Total.max(), 100)
            self.assertEqual(r.Total.min(), 0)

    def test_tie(self):
        r = rank_suppliers(self.offers, PROFILES["Quality first"])
        self.assertEqual(winners(r), "Alpha_Inc, Gamma_Co")
        self.assertEqual(list(r.Rank), [1,1,3,4,5])

    def test_constant(self):
        r = rank_suppliers(self.offers.assign(Delivery=5))
        self.assertTrue(r["Delivery score"].eq(100).all())

    def test_invalid_inputs(self):
        for bad in [self.offers.head(1), self.offers.assign(Price=0),
                    self.offers.assign(Quality=11), self.offers.assign(Delivery=-1),
                    self.offers.assign(Supplier="X"), self.offers.assign(Reliability=None),
                    self.offers.assign(Price=float("inf")), self.offers.drop(columns="Price")]:
            with self.assertRaises(ValueError):
                rank_suppliers(bad)

    def test_invalid_weights(self):
        for w in [dict(DEFAULT, Price=25), dict(DEFAULT, Price=-1, Delivery=56), {}]:
            with self.assertRaises(ValueError):
                rank_suppliers(self.offers, w)

    def test_what_if(self):
        r = rank_suppliers(self.offers, PROFILES["Fast delivery"])
        self.assertEqual(winners(r), "Epsilon_Group")
        series = sweep(self.offers, DEFAULT, "Price")
        self.assertEqual(series.loc[100].idxmax(), "Beta_Supplies")
        self.assertAlmostEqual(series.loc[35,"Alpha_Inc"], 70)

    def test_sqlite(self):
        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            obj = dict(weights=DEFAULT, rows=rank_suppliers(self.offers).to_dict("records"))
            history(obj, db)
            history(obj, db)
            self.assertEqual(len(history(path=db)), 2)
            self.assertEqual(history(path=db)[0][2], obj)


class TestOrders(unittest.TestCase):
    def setUp(self):
        self.raw = pd.read_csv(DATA / "procurement.csv")
        self.orders = clean_orders(self.raw)

    def test_actual_file(self):
        self.assertEqual(len(self.orders), 777)
        self.assertEqual(self.orders.Order_Status.eq("Delivered").sum(), 560)
        for category in self.orders.Item_Category.unique():
            metrics, audit = aggregate(self.orders, category)
            self.assertEqual(len(rank_suppliers(metrics, rating_max=100)), 5)
            self.assertTrue(audit.Eligible.all())

    def test_electronics(self):
        metrics, audit = aggregate(self.orders, "Electronics")
        self.assertEqual(list(audit[["Delivered","Quality","Delivery"]].sum()), [109,89,100])
        r = rank_suppliers(metrics, rating_max=100)
        self.assertEqual(winners(r), "Alpha_Inc")
        self.assertAlmostEqual(r.iloc[0].Total, 80.555918, places=5)

    def test_reject_duplicate_orders(self):
        with self.assertRaises(ValueError):
            clean_orders(pd.concat([self.raw, self.raw.head(1)]))

    def test_missing_data_and_denominators(self):
        df = self.raw.head(5).assign(Supplier="Test", Item_Category="Test",
            Quantity=[10, 90, 100, 25, 30], Defective_Units=[1, 0, None, 2, 31],
            Order_Status=["Delivered"]*3+["Cancelled","Delivered"],
            Negotiated_Price=[10,20,30,500,40], Compliance=["No","Yes","", "Yes","No"],
            Order_Date="2023-02-01", Delivery_Date=["2023-02-03","2023-02-05",None,None,"2023-01-01"])
        m, audit = aggregate(clean_orders(df), "Test")
        self.assertEqual(audit.iloc[0].Delivered, 4)
        self.assertAlmostEqual(m.iloc[0].Quality, 99)
        self.assertEqual(m.iloc[0].Price, 25)
        self.assertAlmostEqual(m.iloc[0].Reliability, 100/3)
        self.assertEqual(m.iloc[0].Delivery, 3)
        m, audit = aggregate(clean_orders(df.assign(Compliance="Unknown")), "Test")
        self.assertTrue(m.empty)
        self.assertFalse(audit.iloc[0].Eligible)
