"""
Batch process demo calls and onboarding transcripts.
Phase 1: Process demo transcripts -> v1
Phase 2: Process onboarding transcripts -> v2+ with changelog
Account IDs derived from filename for consistent demo/onboarding matching.
"""

import json
import re
import sys
from pathlib import Path

# Ensure scripts dir is on path for imports
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from extract_account_memo import extract_from_transcript, company_name_to_account_id
from generate_agent_spec import generate_and_save
from apply_onboarding_update import apply_onboarding
from generate_diff import generate_diff


# Default paths relative to project root
PROJECT_ROOT = SCRIPT_DIR.parent
DEMO_DIR = PROJECT_ROOT / "dataset" / "demo_calls"
ONBOARDING_DIR = PROJECT_ROOT / "dataset" / "onboarding_calls"
ACCOUNTS_DIR = PROJECT_ROOT / "outputs" / "accounts"


def filename_to_account_id(filename_stem: str) -> str:
    """
    Derive account_id from filename for consistent demo/onboarding matching.
    bens_electric_demo -> BENS-ELECTRIC
    bens_electric_onboarding -> BENS-ELECTRIC
    company2_demo -> COMPANY2
    """
    stem = filename_stem
    for suffix in ("_demo", "_onboarding"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
            break
    # Replace underscores with hyphens, uppercase
    s = stem.replace("_", "-")
    s = re.sub(r"-+", "-", s).strip("-")
    return s.upper() if s else ""


def get_account_id_from_demo_path(path: Path) -> str:
    """Get account_id for demo file. Uses filename, falls back to extracted memo."""
    aid = filename_to_account_id(path.stem)
    if aid:
        return aid
    text = path.read_text(encoding="utf-8", errors="replace")
    memo = extract_from_transcript(text, "")
    return memo.get("account_id") or company_name_to_account_id(memo.get("company_name", "")) or path.stem.upper().replace("_", "-")


def get_account_id_from_onboarding_path(path: Path) -> str:
    """Get account_id for onboarding file. Must match demo (same base name)."""
    return filename_to_account_id(path.stem)


def process_demo_transcript(transcript_path: Path) -> Path | None:
    """
    Process a demo transcript: extract memo, generate agent spec, save as v1.
    Returns account_dir if successful, else None.
    """
    text = transcript_path.read_text(encoding="utf-8", errors="replace")
    # Prefer filename-derived account_id for consistent demo/onboarding matching
    account_id = get_account_id_from_demo_path(transcript_path)
    memo = extract_from_transcript(text, account_id)

    aid = account_id or memo.get("account_id")
    if not aid:
        aid = company_name_to_account_id(memo.get("company_name", "")) or transcript_path.stem.upper().replace("_", "-")
    if not aid:
        print(f"  Skip: no account_id for {transcript_path.name}")
        return None

    # Ensure memo has consistent account_id
    memo["account_id"] = aid

    account_dir = ACCOUNTS_DIR / aid
    v1_dir = account_dir / "v1"
    v1_dir.mkdir(parents=True, exist_ok=True)

    memo_path = v1_dir / "memo.json"
    memo_path.write_text(json.dumps(memo, indent=2), encoding="utf-8")
    spec_path = v1_dir / "agent_spec.json"
    generate_and_save(memo_path, spec_path, "v1")

    print(f"  Created v1 for account {aid}")
    return account_dir


def process_onboarding_transcript(transcript_path: Path) -> Path | None:
    """
    Process onboarding transcript for an existing account.
    Account ID from filename (e.g. bens_electric_onboarding -> BENS-ELECTRIC).
    Creates next version and changelog.
    """
    account_id = get_account_id_from_onboarding_path(transcript_path)
    if not account_id:
        account_id = transcript_path.stem.upper().replace("_", "-")

    account_dir = ACCOUNTS_DIR / account_id
    if not account_dir.exists():
        print(f"  Skip: no existing account {account_id} (run demo first)")
        return None

    text = transcript_path.read_text(encoding="utf-8", errors="replace")
    memo, spec, version = apply_onboarding(account_dir, text)

    version_dir = account_dir / version
    prev_versions = sorted(
        [d for d in account_dir.iterdir() if d.is_dir() and d.name.startswith("v")],
        key=lambda d: int(d.name[1:]) if d.name[1:].isdigit() else 0,
    )
    prev_versions = [p for p in prev_versions if p.name != version]

    if prev_versions:
        prev_memo = prev_versions[-1] / "memo.json"
        curr_memo = version_dir / "memo.json"
        changes_path = version_dir / "changes.md"
        if prev_memo.exists() and curr_memo.exists():
            generate_diff(prev_memo, curr_memo, changes_path)
            print(f"  Created {version} with changelog for {account_id}")
        else:
            print(f"  Created {version} for {account_id}")
    else:
        print(f"  Created {version} for {account_id}")

    return account_dir


def run_batch() -> None:
    """Run full batch: demo calls first, then onboarding."""
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    ONBOARDING_DIR.mkdir(parents=True, exist_ok=True)
    ACCOUNTS_DIR.mkdir(parents=True, exist_ok=True)

    print("=== Phase 1: Demo Calls -> v1 ===")
    demo_files = list(DEMO_DIR.glob("*.txt"))
    if not demo_files:
        print("  No .txt files in dataset/demo_calls/")
    for path in sorted(demo_files):
        print(f"Processing {path.name}")
        process_demo_transcript(path)

    print("\n=== Phase 2: Onboarding Calls -> v2+ ===")
    onboarding_files = list(ONBOARDING_DIR.glob("*.txt"))
    if not onboarding_files:
        print("  No .txt files in dataset/onboarding_calls/")
    for path in sorted(onboarding_files):
        account_id = get_account_id_from_onboarding_path(path)
        print(f"Processing {path.name} (account: {account_id or path.stem})")
        process_onboarding_transcript(path)

    print("\nDone.")


def main() -> None:
    run_batch()


if __name__ == "__main__":
    main()
