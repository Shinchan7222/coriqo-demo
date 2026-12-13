# Verifiable AI Agent Logger

Trial prototype built for **Coriqo** — AI trust infrastructure: *prove what your AI did, and who approved it.*

By Aryan Singh Bhati.

## Demo

[Watch the 30-second demo](https://github.com/Shinchan7222/coriqo-demo/blob/main/coriqo-demo.mp4) — an agent session being logged, verification passing, then a tampered entry being caught.

## What it does

Every step an AI agent takes is appended to a **hash-chained log**:

- the prompt sent to the model
- the model's response
- tool calls and their results
- **human approvals** — who approved an action before it happened
- final decisions/actions

Each entry stores the SHA-256 hash of the previous entry. So if anyone later edits, deletes, or reorders a past entry, verification fails and points at the exact entry where the chain broke. The final "head hash" is a single fingerprint for the whole log — anchor it anywhere (a database, a blockchain, an email to yourself) and the entire history becomes tamper-evident.

## Run it

No dependencies, Python 3.8+.

```bash
python3 agent_logger.py demo     # run a demo agent session, then verify
python3 agent_logger.py verify   # verify the saved log
python3 agent_logger.py tamper   # edit a past entry, watch verification catch it
python3 -m unittest test_agent_logger -v   # intact / edited / deleted-entry tests
```

With no API key the demo uses a clearly-labelled stub model, so it runs anywhere at no cost. Set `AI_API_KEY` and the same demo logs a **real** model call instead (any OpenAI-compatible endpoint; `AI_MODEL` and `AI_BASE_URL` override the defaults, e.g. Gemini's compatible endpoint). The logging and verification are identical either way — that is the point.

## Example output

```
Running demo agent session:

  [0] decision   by agent              hash=...
  [1] model_call by agent              hash=...
  [2] model_call by demo-model         hash=...
  [3] tool_call  by agent              hash=...
  [4] tool_call  by lookup_order       hash=...
  [5] approval   by aryan (human)      hash=...
  [6] decision   by agent              hash=...

Verifying log:
  OK: 7 entries verified, chain intact.
```

## Design notes

- **Canonical JSON** (sorted keys, fixed separators) before hashing, so the same entry always produces the same hash.
- **Append-only JSONL file** — one entry per line, easy to stream, diff, and store anywhere.
- Real model interaction is built in (`model_call`, stdlib `urllib`, OpenAI-compatible) and switches on with `AI_API_KEY`; without a key it falls back to a labelled stub so anyone can run the demo. Prompt/response SHA-256 hashes are logged alongside the text, so a production version can drop raw text for privacy and still prove which prompt/response pair occurred.
- Entry types are deliberately small: `model_call`, `tool_call`, `approval`, `decision`.

## What I'd build next

1. Hash-only mode: store prompt/response hashes instead of raw text, for privacy (hashes are already logged).
2. Digital signatures per actor (agent + human approver sign their entries), so approvals can't be forged even by whoever holds the log file.
3. Merkle tree over entries for efficient proofs of a single entry without revealing the whole log.
4. A small web viewer: paste a log, see the chain, approvals, and verification status.
