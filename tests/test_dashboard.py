"""Interactive tests using the Streamlit testing API, without a web browser."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest


class Dashboard(unittest.TestCase):
    def setUp(self):
        mocked = patch.dict(os.environ, {"SSDSS_LOCAL_SQLITE": "0"})
        mocked.start()
        self.addCleanup(mocked.stop)
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=15).run()
        self.assertFalse(self.app.exception)

    def test_controls(self):
        app = self.app
        app.selectbox(key="profile").select("Fast delivery").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.slider(key="weight_Delivery").value, 75)
        app.slider(key="weight_Delivery").set_value(50).run()
        self.assertTrue(app.warning)
        next(b for b in app.sidebar.button if b.label == "Reset weights").click().run()
        self.assertEqual(app.slider(key="weight_Delivery").value, 20)
        self.assertFalse(app.exception)

    def test_category(self):
        app = self.app
        app.sidebar.selectbox[0].select("Kaggle orders").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.sidebar.selectbox[1].value, "Electronics")
        app.sidebar.selectbox[1].select("Packaging").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.sidebar.selectbox[1].value, "Packaging")


    def test_isolated_runs(self):
        with patch("storage.history", side_effect=AssertionError("shared storage accessed")):
            first = self.app
            next(b for b in first.button if b.label == "Save run").click().run()
            self.assertFalse(first.exception)
            self.assertEqual(len(first.session_state["saved_runs"]), 1)
            other = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=15).run()
            self.assertFalse(other.exception)
            self.assertNotIn("saved_runs", other.session_state)
            next(b for b in first.button if b.label == "Clear session history").click().run()
            self.assertFalse(first.exception)
            self.assertNotIn("saved_runs", first.session_state)

    def test_local_mode(self):
        with patch.dict(os.environ, {"SSDSS_LOCAL_SQLITE": "1"}), patch("storage.history", return_value=[]) as db:
            self.app.run()
            next(b for b in self.app.button if b.label == "Save run").click().run()
            self.assertFalse(self.app.exception)
            self.assertTrue(any(c.args and c.args[0] for c in db.call_args_list))
