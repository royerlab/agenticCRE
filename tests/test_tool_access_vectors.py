import importlib.util
import math
from pathlib import Path
import unittest

path = Path(__file__).parents[1] / "scripts/tool-access-evaluation/audit_prediction_vectors.py"
spec = importlib.util.spec_from_file_location("vector_audit", path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class VectorChecks(unittest.TestCase):
    def payload(self):
        return {"predictions": [1., 3., 5.], "mean": 3., "min": 1., "max": 5.,
                "std": math.sqrt(8 / 3), "num_tasks": 3, "target_celltype": "muscle", "timepoint": "24hpf",
                "target_mean": 5., "background_mean": 2., "target_count": 1, "background_count": 2,
                "log_gap_formula": "ln(target_mean + eps) - ln(background_mean + eps)",
                "log_gap_epsilon": .1, "log_gap": math.log(5.1) - math.log(2.1)}

    def partition(self):
        return {"target_celltypes": ["muscle"], "timepoint": "24hpf", "target_indices": [2], "background_indices": [0, 1]}

    def test_recomputes_independent_means_and_score(self):
        p = self.payload()
        self.assertEqual(mod.check_vector(p, [self.partition()])["checks"]["log_gap"]["status"], "pass")
        p["background_mean"] = 1.
        self.assertEqual(mod.check_vector(p, [self.partition()])["checks"]["background_mean"]["status"], "fail")

    def test_different_stage_never_confirms_target_numbers(self):
        partition = self.partition()
        partition["timepoint"] = "16hpf"
        result = mod.check_vector(self.payload(), [partition])
        self.assertEqual(result["partition_status"], "unknown")
        self.assertNotIn("target_mean", result["checks"])

    def test_conflicting_partitions_are_unknown(self):
        other = self.partition()
        other["target_indices"] = [1]
        self.assertEqual(mod.check_vector(self.payload(), [self.partition(), other])["partition_status"], "conflicting_filter_returns")

    def test_formula_cannot_be_guessed_from_metric_name(self):
        p = self.payload()
        p["log_gap_formula"] = "log10(target/background)"
        self.assertEqual(mod.check_vector(p, [self.partition()])["checks"]["log_gap"]["status"], "unknown")

    def test_missing_nonfinite_and_empty_vectors_are_unknown(self):
        for p in ({}, {"predictions": []}, {"predictions": [float("nan")]}):
            self.assertEqual(mod.check_vector(p)["status"], "unknown")

    def test_absent_reported_statistics_cannot_pass(self):
        self.assertEqual(mod.check_vector({"predictions": [1., 2.]})["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
