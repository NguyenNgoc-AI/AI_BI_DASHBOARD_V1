"""Compare the two public pipelines on the same seed without writing exports."""
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from backend.synthetic_generator.pipeline import generate_synthetic_dataset
from data_engine.generator.pipeline import SyntheticDataPipeline


class SyntheticComparisonTests(unittest.TestCase):
    def test_common_sales_contract(self):
        path = Path(__file__).resolve().parents[2] / "data/reference/ecommerce_seed.csv"
        seed = pd.read_csv(path, nrows=500)
        count = 100
        bootstrap = generate_synthetic_dataset(seed.to_dict("records"), count, seed=42)
        scenario = SyntheticDataPipeline(random_state=42).run(
            n_samples=count, seed_data=seed.copy(), export_csv=False,
        )
        self.assertFalse(scenario["has_blocking_errors"])
        self.assertIn("validity", bootstrap["validation"])
        columns = ["net_sales", "cogs", "net_profit"]
        for name, frame in [("bootstrap", pd.DataFrame(bootstrap["rows"])),
                            ("scenario", scenario["dataframe"])]:
            with self.subTest(engine=name):
                self.assertEqual(len(frame), count)
                self.assertTrue(set(seed.columns).issubset(frame.columns),
                                sorted(set(seed.columns) - set(frame.columns)))
                self.assertTrue(frame["order_id"].notna().all())
                self.assertTrue(np.isfinite(frame[columns].to_numpy(dtype=float)).all())
                self.assertTrue((frame[["net_sales", "cogs"]] >= 0).all().all())
                # Report business-rule fidelity separately from schema compatibility.
                residual = (frame["net_sales"] - frame["cogs"] - frame["gross_profit"]).abs()
                matches = int((residual <= 0.01).sum())
                print(f"{name}: gross_profit consistent within 0.01 on {matches}/{count} rows")
                for key in columns:
                    self.assertGreater(frame[key].nunique(), 1)
