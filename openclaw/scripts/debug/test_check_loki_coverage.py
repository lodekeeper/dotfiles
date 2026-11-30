import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("check-loki-coverage.py")
spec = importlib.util.spec_from_file_location("loki_coverage", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CoverageTest(unittest.TestCase):
    def setUp(self):
        self.expected = {"start": 3600, "end": 10800, "step": 3600, "streams": [
            {"instance": "native-a", "unit": "beacon.service"},
            {"instance": "native-a", "unit": "validator.service"},
            {"instance": "native-b", "unit": "beacon.service"}]}
        self.envelope = {"params": {"start": 3600, "end": 10800, "step": 3600,
                                   "query": 'sum by(instance,unit)(count_over_time({job="systemd"}[1h]))'},
                         "response": {"status": "success", "data": {"resultType": "matrix", "result": [
                             {"metric": dict(s), "values": [[t, "2"] for t in (3600, 7200, 10800)]}
                             for s in self.expected["streams"]]}}}
        self.rows = self.envelope["response"]["data"]["result"]

    def test_complete_explicit_inventory_not_cartesian(self):
        result = module.check(self.envelope, self.expected)
        self.assertEqual((result["verdict"], result["coveredStreams"]), ("covered", 3))

    def test_missing_stream_does_not_shrink_expectations(self):
        self.rows.pop()
        result = module.check(self.envelope, self.expected)
        self.assertEqual(result["verdict"], "incomplete")
        self.assertEqual(result["streams"][2]["status"], "missing")
        self.assertEqual(result["streams"][2]["uncoveredTimestamps"], [3600, 7200, 10800])

    def test_interior_missing_and_zero_bins(self):
        self.rows[0]["values"].pop(1)
        self.rows[1]["values"][1][1] = "0"
        result = module.check(self.envelope, self.expected)
        self.assertEqual(result["verdict"], "incomplete")
        for stream in result["streams"][:2]:
            self.assertEqual(stream["uncoveredTimestamps"], [7200])

    def test_empty_result_is_incomplete_not_green(self):
        self.rows.clear()
        self.assertEqual(module.check(self.envelope, self.expected)["coveredStreams"], 0)

    def test_docker_labels_do_not_satisfy_native_inventory(self):
        for row in self.rows:
            row["metric"] = {"instance": row["metric"]["instance"], "job": "beacon"}
        self.assertEqual(module.check(self.envelope, self.expected)["verdict"], "incomplete")

    def test_container_inventory_supported_without_native_assumptions(self):
        expected = {**self.expected, "streams": [{"instance": "docker-a", "job": "beacon"}]}
        self.rows[:] = [{"metric": expected["streams"][0], "values": [[t, "1"] for t in (3600,7200,10800)]}]
        self.assertEqual(module.check(self.envelope, expected)["verdict"], "covered")

    def test_invalid_samples_fail_closed(self):
        for sample in ([7200, "NaN"], [7200, "Infinity"], [7200, "-1"], [7200, True],
                       [7200, None], [7200.5, "1"], [True, "1"], [9999, "1"], [7200]):
            with self.subTest(sample=sample):
                payload = copy.deepcopy(self.envelope)
                payload["response"]["data"]["result"][0]["values"][1] = sample
                with self.assertRaises(ValueError):
                    module.check(payload, self.expected)

    def test_duplicates_fail_closed(self):
        for kind in ("sample", "series", "inventory"):
            with self.subTest(kind=kind):
                payload, expected = copy.deepcopy(self.envelope), copy.deepcopy(self.expected)
                rows = payload["response"]["data"]["result"]
                if kind == "sample":
                    rows[0]["values"].append([7200, "1"])
                elif kind == "series":
                    duplicate = copy.deepcopy(rows[0])
                    duplicate["metric"]["logstream"] = "stderr"
                    rows.append(duplicate)
                else:
                    expected["streams"].append(expected["streams"][0])
                with self.assertRaises(ValueError):
                    module.check(payload, expected)

    def test_response_errors_and_range_mismatch(self):
        variants = []
        for key, value in (("status", "error"), ("warnings", ["partial data"])):
            payload = copy.deepcopy(self.envelope)
            payload["response"][key] = value
            variants.append(payload)
        payload = copy.deepcopy(self.envelope)
        payload["response"]["data"]["resultType"] = "streams"
        variants.append(payload)
        for key in ("start", "end", "step"):
            payload = copy.deepcopy(self.envelope)
            payload["params"][key] += 3600
            variants.append(payload)
        for payload in variants:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                module.check(payload, self.expected)

    def test_manifest_and_schema_validation(self):
        for expected in ({}, {**self.expected, "streams": []},
                         {**self.expected, "step": 0}, {**self.expected, "end": 10801},
                         {**self.expected, "end": 1000000000},
                         {**self.expected, "streams": [{"instance": "a"}, {"job": "beacon"}]}):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                module.check(self.envelope, expected)
        for payload in ([], {}, {**self.envelope, "response": None}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                module.check(payload, self.expected)

    def test_cli_exit_contract_and_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            saved, expected = Path(directory)/"saved.json", Path(directory)/"expected.json"
            expected.write_text(json.dumps(self.expected))
            for status in (0, 1, 2):
                if status == 1:
                    self.rows.pop()
                saved.write_text("{" if status == 2 else json.dumps(self.envelope))
                result = subprocess.run([sys.executable, str(SCRIPT), "--input", str(saved),
                                         "--expect", str(expected)], capture_output=True, text=True)
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertEqual(json.loads(result.stdout)["verdict"], ("covered", "incomplete", "unknown")[status])


if __name__ == "__main__":
    unittest.main()
