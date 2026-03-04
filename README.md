# Clara — Zero-Cost Automation Pipeline for Retell AI Agents

A rule-based pipeline that processes demo call transcripts and onboarding transcripts to generate and update Retell AI agent configurations. **No paid APIs, no LLMs**—everything runs locally using regex and heuristics.

## Architecture

```
┌─────────────────────┐     ┌──────────────────────┐     ┌─────────────────────┐
│  Demo Transcripts   │────▶│  extract_account_    │────▶│  Account Memo JSON   │
│  (dataset/demo_     │     │  memo.py             │     │  (structured data)   │
│   calls/*.txt)      │     └──────────────────────┘     └──────────┬──────────┘
└─────────────────────┘                                              │
                                                                     ▼
┌─────────────────────┐     ┌──────────────────────┐     ┌─────────────────────┐
│  Onboarding         │────▶│  apply_onboarding_   │────▶│  Updated Memo v2+   │
│  Transcripts        │     │  update.py           │     │  + Agent Spec       │
│  (dataset/          │     └──────────────────────┘     └──────────┬──────────┘
│   onboarding_*.txt) │                                              │
└─────────────────────┘                                              │
                                                                     ▼
                    ┌──────────────────────┐     ┌─────────────────────┐
                    │  generate_agent_     │◀────│  generate_diff.py   │
                    │  spec.py             │     │  (v1 vs v2 ->       │
                    └──────────┬───────────┘     │   changes.md)       │
                               │                 └─────────────────────┘
                               ▼
                    ┌─────────────────────┐
                    │  Retell Agent Spec  │
                    │  JSON (ready for    │
                    │  deployment)        │
                    └─────────────────────┘
```

## Project Structure

```
Clara/
├── scripts/
│   ├── extract_account_memo.py   # Extract structured memo from transcript
│   ├── generate_agent_spec.py    # Build Retell agent JSON from memo
│   ├── apply_onboarding_update.py# Apply onboarding -> next version
│   ├── generate_diff.py          # Compare versions -> changes.md
│   └── batch_process.py          # Run full pipeline on dataset
├── dataset/
│   ├── demo_calls/               # Demo call transcripts (*.txt)
│   └── onboarding_calls/         # Onboarding transcripts (*.txt)
├── outputs/
│   └── accounts/
│       └── <account_id>/
│           ├── v1/
│           │   ├── memo.json
│           │   └── agent_spec.json
│           └── v2/
│               ├── memo.json
│               ├── agent_spec.json
│               └── changes.md    # Changelog vs v1
├── workflows/
├── README.md
└── requirements.txt
```

## How to Run the Pipeline

### Prerequisites

- Python 3.10+
- No external dependencies (standard library only)

Run all commands from the **project root** (`Clara/`).

### Single Script Usage

**1. Extract account memo from a transcript:**
```bash
python scripts/extract_account_memo.py dataset/demo_calls/bens_electric_demo.txt outputs/accounts/BENS-ELECTRIC/v1/memo.json
```

**2. Generate agent spec from memo:**
```bash
python scripts/generate_agent_spec.py outputs/accounts/BENS-ELECTRIC/v1/memo.json outputs/accounts/BENS-ELECTRIC/v1/agent_spec.json v1
```

**3. Apply onboarding update to an existing account:**
```bash
python scripts/apply_onboarding_update.py outputs/accounts/BENS-ELECTRIC dataset/onboarding_calls/bens_electric_onboarding.txt
```

**4. Generate diff between two memos:**
```bash
python scripts/generate_diff.py outputs/accounts/BENS-ELECTRIC/v1/memo.json outputs/accounts/BENS-ELECTRIC/v2/memo.json outputs/accounts/BENS-ELECTRIC/v2/changes.md
```

### Batch Process (Recommended)

Process all demo and onboarding transcripts in one run:

```bash
python scripts/batch_process.py
```

This will:
1. Read all `*.txt` files from `dataset/demo_calls/`
2. Extract memos, generate agent specs, save as `v1` under `outputs/accounts/<account_id>/`
3. Read all `*.txt` files from `dataset/onboarding_calls/`
4. For each onboarding file `<account_id>.txt`, update the matching account and create `v2` (or v3, v4…)
5. Generate `changes.md` when a new version is created

## Folder Structure & Versioning

- **Account ID** is derived from filenames for consistency: `bens_electric_demo.txt` and `bens_electric_onboarding.txt` both map to `BENS-ELECTRIC`.
- **Demo transcripts** use `*_demo.txt`; the account ID comes from the stem (e.g. `bens_electric` → `BENS-ELECTRIC`).
- **Onboarding transcripts** use `*_onboarding.txt` with the same stem to match (e.g. `bens_electric_onboarding.txt` updates `BENS-ELECTRIC`).
- Each account has versioned folders: `v1`, `v2`, `v3`, …
- `v1` = initial output from demo transcript.
- `v2+` = output after applying onboarding transcript(s). Each version includes `memo.json`, `agent_spec.json`, and `changes.md` (when previous version exists).

## Processing the Dataset

1. **Add demo transcripts** to `dataset/demo_calls/` as `.txt` files (e.g. `bens_electric_demo.txt`). Fireflies chat format is supported:
   ```
   11:18:43 From BP : info@company.com
   11:21:16 From BP : Company Name
   11:21:24 From BP : Contact Person
   11:21:41 From BP : 403-870-8494
   ```
2. **Run batch process** once to create `v1` for each account.
3. **Add onboarding transcripts** to `dataset/onboarding_calls/` with matching stems (e.g. `bens_electric_onboarding.txt`).
4. **Run batch process again** to create `v2` (or next version) and changelogs.

Sample transcripts are included for testing.

## Known Limitations

- **Rule-based extraction only** — No LLM; accuracy depends on transcript phrasing and keyword coverage.
- **No inference** — If information is not present or does not match patterns, it goes to `questions_or_unknowns`.
- **Simple merge** — Onboarding merge is additive; conflicting updates may need manual review.
- **English-focused** — Regex and keywords target English transcripts.
- **Single-account transcripts** — Each transcript is assumed to describe one account.

## Production Improvements

In a production setting, you would typically:

1. **Use an LLM** for extraction and summarization to handle varied phrasing.
2. **Add validation** — Schema validation, phone/address formatting, timezone normalization.
3. **Add tests** — Unit tests for extraction patterns, integration tests for the full pipeline.
4. **Use a proper diff** — Structured diffing (e.g. jsondiff) for finer changelog granularity.
5. **Add retries and logging** — Robust error handling, structured logging.
6. **Support more formats** — PDF, DOCX, web forms, API ingestion.
7. **Add a CLI** — `argparse` or `click` for better UX.
8. **Deploy Retell** — Automate pushing `agent_spec.json` to Retell via their API.
