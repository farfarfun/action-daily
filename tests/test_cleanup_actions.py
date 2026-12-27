import json
import unittest
from unittest.mock import patch

from scripts import cleanup_actions as job


class CleanupTest(unittest.TestCase):
    @patch.object(job, "api")
    def test_scope_and_cutoff(self, api):
        repo = "farfarfun/example"
        cutoff = "2026-12-20T00:00:00Z"
        run = {
            "repository": {"full_name": repo},
            "created_at": cutoff,
            "status": "completed",
            "id": 42,
        }
        api.return_value = json.dumps({"workflow_runs": [run]})
        for name in ("farfarfun-action/example", repo):
            with self.assertRaises(ValueError):
                job.cleanup(name, cutoff)
        self.assertEqual(api.call_count, 1)

        run["created_at"] = "2026-12-19T23:59:59Z"
        api.return_value = json.dumps({"workflow_runs": [run]})
        with patch.object(job.time, "sleep"):
            self.assertEqual(job.cleanup(repo, cutoff), 1)
        api.assert_called_with("--method", "DELETE", f"repos/{repo}/actions/runs/42")
