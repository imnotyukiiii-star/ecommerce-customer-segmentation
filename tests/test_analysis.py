import unittest

import pandas as pd

from scripts.customer_segmentation_analysis import (
    clean_data,
    evaluate_holdout,
    rfm_features,
)


class AnalysisTests(unittest.TestCase):
    def test_exclusions_are_mutually_exclusive_and_sales_reconcile(self):
        raw = pd.DataFrame({
            "InvoiceNo": ["1", "C2", "C3", "4", "5", "6"],
            "CustomerID": [1, None, 1, 1, 1, 2],
            "InvoiceDate": ["2021-01-01"] * 5 + ["invalid"],
            "Quantity": [2, -1, -1, 0, 1, 1],
            "UnitPrice": [3, 3, 3, 3, 0, 3],
            "Country": ["UK"] * 6,
            "Description": ["item"] * 6,
        })
        cleaned, audit = clean_data(raw)
        self.assertEqual(cleaned["Revenue"].tolist(), [6])
        self.assertEqual(audit["RowsRemoved"].tolist(), [0, 1, 1, 1, 1, 1])

    def test_rfm_counts_invoices_and_excludes_snapshot_day(self):
        transactions = pd.DataFrame({
            "CustomerID": ["1", "1", "1", "1", "2"],
            "InvoiceNo": ["10", "10", "11", "12", "13"],
            "InvoiceDate": pd.to_datetime([
                "2021-01-01", "2021-01-01", "2021-01-02",
                "2021-01-03", "2021-01-03",
            ]),
            "Revenue": [5, 6, 10, 1000, 1000],
        })
        rfm = rfm_features(transactions, pd.Timestamp("2021-01-03"))
        self.assertEqual(rfm.index.tolist(), ["1"])
        self.assertEqual(rfm.loc["1"].tolist(), [1, 2, 21])

    def test_holdout_excludes_new_customers_and_end_date(self):
        transactions = pd.DataFrame({
            "CustomerID": ["1", "2", "3", "4", "1", "5", "4"],
            "InvoiceNo": ["10", "11", "12", "13", "14", "15", "16"],
            "InvoiceDate": pd.to_datetime([
                "2021-01-01", "2021-01-02", "2021-01-03", "2021-01-04",
                "2021-01-05", "2021-01-05", "2021-01-07",
            ]),
            "Revenue": [5, 10, 20, 50, 12, 200, 300],
        })
        start, result = evaluate_holdout(transactions, pd.Timestamp("2021-01-07"), days=2)
        self.assertEqual(start, pd.Timestamp("2021-01-05"))
        self.assertEqual(result["Customers"].sum(), 4)
        self.assertEqual(result["Buyers"].sum(), 1)
        self.assertEqual(result["ObservedSalesGBP"].sum(), 12)
        self.assertTrue(result["PurchaseRateLower95"].between(0, 1).all())
        self.assertTrue(result["PurchaseRateUpper95"].between(0, 1).all())


if __name__ == "__main__":
    unittest.main()
