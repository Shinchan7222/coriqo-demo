#!/usr/bin/env python3
"""
Verifiable AI Agent Logger — trial prototype for Coriqo.

Idea: every step an AI agent takes (prompt sent to a model, model response,
tool call, human approval) is appended to a hash-chained log. Each entry
contains the SHA-256 hash of the previous entry, so if anyone edits,
deletes, or reorders a past entry, verification fails and shows exactly
where the chain broke.

That gives you a simple answer to Coriqo's core question:
"prove what your AI did, and who approved it."

Run:
    python3 agent_logger.py demo     # run an agent session + verify
    python3 agent_logger.py verify   # verify the saved log file
    python3 agent_logger.py tamper   # tamper with the log, then verify (fails)

With no API key the demo uses a clearly-labelled stub model, so it runs
anywhere. To log a REAL model call instead, set an OpenAI-compatible key:

    AI_API_KEY=... python3 agent_logger.py demo
    # optional: AI_MODEL=gpt-4o-mini (default) or, for Gemini's
    # OpenAI-compatible endpoint:
    # AI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
    # AI_MODEL=gemini-2.0-flash

No dependencies. Python 3.8+.
"""

import hashlib
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agent_log.jsonl")
GENESIS_HASH = "0" * 64


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def entry_hash(entry: dict) -> str:
    """Hash everything in the entry except the hash field itself."""
    payload = {k: v for k, v in entry.items() if k != "hash"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return sha256(canonical)


class VerifiableAgentLogger:
    """Append-only, hash-chained log of agent activity."""

    def __init__(self, path: str = LOG_FILE):
        self.path = path
        self.entries = self._load()
        self.prev_hash = self.entries[-1]["hash"] if self.entries else GENESIS_HASH

    def _load(self):
        if not os.path.exists(self.path):
            return []
        with open(self.path, "r", encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def log(self, event_type: str, actor: str, data: dict) -> dict:
        entry = {
            "index": len(self.entries),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,   # model_call | tool_call | approval | decision
            "actor": actor,             # agent name, model name, or human approver
            "data": data,
            "prev_hash": self.prev_hash,
        }
        entry["hash"] = entry_hash(entry)
        self.entries.append(entry)
        self.prev_hash = entry["hash"]
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        print(f"  [{entry['index']}] {event_type:<10} by {actor:<18} hash={entry['hash'][:12]}...")
        return entry

    def verify(self) -> bool:
        """Recompute every hash and check the chain links. True = intact."""
        entries = self._load()
        prev = GENESIS_HASH
        for i, entry in enumerate(entries):
            if entry.get("index") != i:
                print(f"  FAIL at entry {i}: index mismatch (deleted/reordered?)")
                return False
            if entry.get("prev_hash") != prev:
                print(f"  FAIL at entry {i}: prev_hash does not match previous entry")
                return False
            if entry_hash(entry) != entry.get("hash"):
                print(f"  FAIL at entry {i}: content was modified after logging")
                return False
            prev = entry["hash"]
        print(f"  OK: {len(entries)} entries verified, chain intact.")
        print(f"  Head hash (anchor this anywhere to prove the whole log): {prev}")
        return True


# ---------------------------------------------------------------------------
# Model call: real if AI_API_KEY is set, clearly-labelled stub otherwise.
# Either way the logging/verification is exactly the same — that is the point:
# the log proves what was asked, what came back, and who approved acting on it.
# ---------------------------------------------------------------------------

def model_call(prompt: str):
    """Return (model_name, response_text). Real OpenAI-compatible call when
    AI_API_KEY is set (works for OpenAI, Gemini's compatible endpoint, etc.);
    otherwise a stub so the demo runs with no key and no cost."""
    api_key = os.environ.get("AI_API_KEY")
    if not api_key:
        time.sleep(0.05)
        return "demo-model (stub, no API key set)", \
            f"Draft reply generated for: '{prompt[:40]}...'"
    model = os.environ.get("AI_MODEL", "gpt-4o-mini")
    base = os.environ.get("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")
    req = urllib.request.Request(
        base + "/chat/completions", data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return model, data["choices"][0]["message"]["content"]


def run_demo():
    if os.path.exists(LOG_FILE):
        os.remove(LOG_FILE)
    log = VerifiableAgentLogger()

    print("Running demo agent session:\n")
    log.log("decision", "agent", {"task": "Reply to a customer support ticket"})

    prompt = "Write a polite reply: customer says their order arrived damaged."
    model_name, response = model_call(prompt)
    # Log hashes alongside the text: a production version can drop the raw
    # text and keep only prompt_hash/response_hash for privacy, and the
    # chain still proves exactly which prompt/response pair occurred.
    log.log("model_call", "agent", {"model": model_name, "prompt": prompt,
                                    "prompt_hash": sha256(prompt)})
    log.log("model_call", model_name, {"response": response,
                                       "response_hash": sha256(response)})

    log.log("tool_call", "agent", {"tool": "lookup_order", "args": {"order_id": "ORD-1234"}})
    log.log("tool_call", "lookup_order", {"result": "delivered, photo proof attached"})

    # The important Coriqo bit: who approved the action before it happened.
    log.log("approval", "aryan (human)", {"action": "send_reply", "approved": True})
    log.log("decision", "agent", {"action": "send_reply", "status": "sent"})

    print("\nVerifying log:")
    log.verify()
    print(f"\nLog saved to {LOG_FILE}")


def run_tamper():
    """Edit a past entry, then show verification catching it."""
    entries = []
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        entries = [json.loads(line) for line in f if line.strip()]
    if len(entries) < 3:
        print("Run the demo first: python3 agent_logger.py demo")
        return
    print("Tampering: changing entry 2's response after the fact...\n")
    entries[2]["data"]["response"] = "Edited later to hide what the AI said."
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e) + "\n")
    print("Verifying tampered log:")
    VerifiableAgentLogger().verify()
    print("\nTampering detected — that is the point. Re-run demo to reset.")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "demo":
        run_demo()
    elif cmd == "verify":
        VerifiableAgentLogger().verify()
    elif cmd == "tamper":
        run_tamper()
    else:
        print(__doc__)
