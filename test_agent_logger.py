"""Tests: run with `python3 -m unittest test_agent_logger -v`."""
import json
import os
import tempfile
import unittest

from agent_logger import VerifiableAgentLogger


class TestVerifiableAgentLogger(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".jsonl")
        os.close(fd)
        os.remove(self.path)
        self.log = VerifiableAgentLogger(self.path)
        self.log.log("model_call", "agent", {"prompt": "hi"})
        self.log.log("approval", "aryan (human)", {"approved": True})
        self.log.log("decision", "agent", {"action": "send", "status": "sent"})

    def tearDown(self):
        if os.path.exists(self.path):
            os.remove(self.path)

    def test_intact_chain_verifies(self):
        self.assertTrue(VerifiableAgentLogger(self.path).verify())

    def test_edited_entry_is_caught(self):
        with open(self.path, encoding="utf-8") as f:
            entries = [json.loads(line) for line in f if line.strip()]
        entries[0]["data"]["prompt"] = "edited later"
        with open(self.path, "w", encoding="utf-8") as f:
            for e in entries:
                f.write(json.dumps(e) + "\n")
        self.assertFalse(VerifiableAgentLogger(self.path).verify())

    def test_deleted_entry_is_caught(self):
        with open(self.path, encoding="utf-8") as f:
            lines = f.readlines()
        with open(self.path, "w", encoding="utf-8") as f:
            f.writelines([lines[0], lines[2]])
        self.assertFalse(VerifiableAgentLogger(self.path).verify())


if __name__ == "__main__":
    unittest.main()
