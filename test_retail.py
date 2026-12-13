import sys
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent / "app"
sys.path.insert(0, str(APP))
import retail
from imports import read_upload
from simulator import generate

SAMPLE = b"Order Date,Product Name,Qty,Sales\n2025-01-01,Lamp,2,40\n2025-01-31,Lamp,-1,-20\n"


class RetailTests(unittest.TestCase):
    def test_generation(self):
        df = generate(5000)
        pd.testing.assert_frame_equal(df, generate(5000))
        self.assertEqual(len(df), 5000)
        self.assertEqual(df.Description.nunique(), df["Product ID"].nunique())
        refunds = df[df.Quantity < 0]
        self.assertEqual(len(refunds), 200)
        pairs = df[df.Invoice.isin(refunds.Invoice)].groupby("Invoice")
        self.assertTrue(pairs.Revenue.sum().eq(0).all())
        self.assertTrue((pairs.InvoiceDate.max() > pairs.InvoiceDate.min()).all())
        self.assertTrue(((df.Price - df["Unit Cost"])*df.Quantity - df.Profit).abs().lt(.001).all())

    def test_csv(self):
        df = read_upload(SAMPLE, "sample.csv")
        self.assertEqual(df.Revenue.sum(), 20)
        self.assertIsNone(retail.segments(df))
        self.assertTrue(df.Price.eq(20).all())
        self.assertIn(b"' =1+1,-2", retail.csv_bytes(pd.DataFrame({"name": [" =1+1"], "net": [-2]})))

    def test_excel(self):
        stream = BytesIO()
        pd.DataFrame({"Date":["2025-01-01"], "Product":["Chair"], "Quantity":[3],
                      "Unit Price":[12], "Customer ID":["C007"]}).to_excel(stream, index=False)
        df = read_upload(stream.getvalue(), "sample.xlsx")
        self.assertEqual(df.Revenue.sum(), 36)
        self.assertEqual(df["Customer ID"].iloc[0], "C007")

    def test_invalid(self):
        for data in [b"", b"Date\n1", SAMPLE.replace(b"2025", b"oops"),
                     SAMPLE.replace(b"-20", b"20"), SAMPLE.replace(b"40", b"inf"),
                     SAMPLE.replace(b",2,", b",0,")]:
            with self.assertRaises(ValueError):
                read_upload(data, "file.csv")
        with self.assertRaises(ValueError):
            read_upload(b"invalid", "test.xlsx")

    def test_forecast(self):
        monthly = retail.summaries(generate(5000))[0]
        scores, history, future = retail.forecast(monthly, 12)
        self.assertEqual((len(history), len(future)), (48, 12))
        self.assertEqual(history["Last year"].iloc[0], monthly.Revenue.iloc[0])
        monthly.loc[12, "Revenue"] *= 3
        self.assertEqual(history["Linear trend"].iloc[0], retail.forecast(monthly)[1]["Linear trend"].iloc[0])
        self.assertEqual(len(retail.forecast(monthly.head(10))[0]), 2)
        for bad in (monthly.head(6), monthly.drop(index=2)):
            with self.assertRaises(ValueError):
                retail.forecast(bad)

    def test_inventory(self):
        df = read_upload(SAMPLE, "orders.csv")
        self.assertEqual(retail.inventory(df, 31, 7, 3).UnitsSold.iloc[0], 2)
        self.assertEqual(retail.inventory(df, 31, 30, 3)["Reorder point"].iloc[0], 3)
        with self.assertRaises(ValueError):
            retail.inventory(df, 0, 1, 0)

    def test_segments(self):
        groups = retail.segments(generate(5000))
        self.assertTrue(groups.index.is_unique)
        self.assertEqual(groups.Cluster.nunique(), 4)

    def test_dashboard(self):
        with patch("streamlit.sidebar.download_button", wraps=st.sidebar.download_button) as exports:
            ui = AppTest.from_file(str(APP/"app.py"), default_timeout=180).run()
            self.assertFalse(ui.exception or ui.error)
            self.assertEqual(ui.metric[0].value, "GBP 152,956,008.12")
            self.assertEqual(ui.metric[2].value, "3,000")
            self.assertEqual(len(ui.get("plotly_chart")), 6)
            self.assertTrue(exports.call_args.args[1].startswith(b"%PDF"))
            self.assertAlmostEqual(ui.session_state["analysis"][1][2].Revenue.sum(), 152956008.12)
            scores = retail.forecast(ui.session_state["analysis"][1][2])[0]
            self.assertAlmostEqual(scores.MAE["Last year"], 221487.38, places=2)
            ui.selectbox(key="market").select("France")
            ui.number_input[0].set_value(14)
            ui.text_input[0].set_value("lamp").run()
            self.assertFalse(ui.exception)
            self.assertEqual(ui.metric[3].value, "1")
            self.assertTrue(ui.dataframe[-1].value.Product.str.contains("lamp").all())
            ui.radio[0].set_value("Upload file").run()
            self.assertFalse(ui.exception)
            raw = BytesIO(SAMPLE)
            raw.name = "sales.csv"
            with patch("streamlit.sidebar.file_uploader", return_value=raw):
                ui.run()
                self.assertFalse(ui.exception or ui.error)
                self.assertEqual(ui.metric[0].value, "GBP 20.00")
            raw = BytesIO(b"bad")
            raw.name = "broken.xlsx"
            with patch("streamlit.sidebar.file_uploader", return_value=raw):
                ui.run()
                self.assertTrue(ui.error)
                self.assertFalse(ui.exception)


if __name__ == "__main__":
    unittest.main()
