"""
Apply onboarding transcript to existing account.
Updates memo, regenerates agent spec, saves as next version.
"""

import json
import re
from pathlib import Path

# Import extraction and generation
from extract_account_memo import extract_from_transcript
from generate_agent_spec import build_agent_spec


def _is_valid_company_name(s: str) -> bool:
    """Reject values that look like business hours or phrases, not company names."""
    if not s or len(s) > 60:
        return False
    lower = s.lower()
    if "am" in lower or "pm" in lower or "hours" in lower:
        return False
    if re.search(r"\d{1,2}\s*:\s*\d{2}", s):
        return False
    # Reject long phrases (e.g. "expanding our services to include...")
    words = s.split()
    if len(words) > 6:
        return False
    if any(w in lower for w in ("expand", "include", "services to", "we ", "our ")):
        return False
    return True


def merge_memo(base: dict, update: dict) -> dict:
    """
    Merge onboarding memo into base memo.
    Update overwrites base for non-empty fields.
    Arrays: merge unique; never replace with update-only for critical lists.
    """
    result = base.copy()
    result["questions_or_unknowns"] = list(
        set(base.get("questions_or_unknowns", [])) - set(update.get("questions_or_unknowns", []))
    )

    for key, val in update.items():
        if key == "questions_or_unknowns":
            for u in val:
                if u not in result["questions_or_unknowns"]:
                    result["questions_or_unknowns"].append(u)
            continue
        if isinstance(val, dict) and isinstance(result.get(key), dict):
            merged = result[key].copy()
            for k, v in val.items():
                if v:
                    merged[k] = v
            result[key] = merged
        elif isinstance(val, list):
            base_list = result.get(key)
            if isinstance(base_list, list) and base_list:
                combined = list(base_list)
                for item in val:
                    if item and item not in combined and _valid_list_item(key, item):
                        combined.append(item)
                result[key] = combined
            elif val:
                result[key] = [x for x in val if _valid_list_item(key, x)]
        elif val:
            if key == "company_name" and not _is_valid_company_name(str(val)):
                continue
            result[key] = val

    return result


def _valid_list_item(key: str, item: str) -> bool:
    """Filter out garbage list items."""
    s = str(item).strip()
    if not s or len(s) > 100:
        return False
    if "\n" in s:
        return False
    if key == "services_supported" and s.startswith("Account ID"):
        return False
    return True


def get_next_version(account_dir: Path) -> str:
    """Determine next version (v1, v2, v3, ...)."""
    existing = [d.name for d in account_dir.iterdir() if d.is_dir() and d.name.startswith("v")]
    versions = []
    for v in existing:
        try:
            n = int(v[1:])
            versions.append(n)
        except ValueError:
            pass
    next_num = max(versions, default=0) + 1
    return f"v{next_num}"


def apply_onboarding(
    account_dir: Path,
    onboarding_text: str,
) -> tuple[dict, dict, str]:
    """
    Apply onboarding transcript to account.
    Returns (memo, agent_spec, version).
    """
    version = get_next_version(account_dir)
    version_dir = account_dir / version
    version_dir.mkdir(parents=True, exist_ok=True)

    # Find latest memo
    prev_versions = sorted(
        [d for d in account_dir.iterdir() if d.is_dir() and d.name.startswith("v")],
        key=lambda d: int(d.name[1:]) if d.name[1:].isdigit() else 0,
        reverse=True,
    )
    base_memo = {}
    if prev_versions:
        base_memo_path = prev_versions[0] / "memo.json"
        if base_memo_path.exists():
            base_memo = json.loads(base_memo_path.read_text(encoding="utf-8"))

    # Extract from onboarding
    account_id = base_memo.get("account_id", "")
    update_memo = extract_from_transcript(onboarding_text, account_id)

    # Merge
    merged_memo = merge_memo(base_memo, update_memo)

    # Preserve account_id from folder for consistency between demo/onboarding
    merged_memo["account_id"] = account_dir.name

    # Save memo
    memo_path = version_dir / "memo.json"
    memo_path.write_text(json.dumps(merged_memo, indent=2), encoding="utf-8")

    # Generate and save agent spec
    spec = build_agent_spec(merged_memo, version)
    spec_path = version_dir / "agent_spec.json"
    spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")

    return merged_memo, spec, version


def main() -> None:
    """CLI entrypoint."""
    import sys
    if len(sys.argv) < 3:
        print("Usage: python apply_onboarding_update.py <account_dir> <onboarding_transcript.txt>")
        sys.exit(1)
    account_dir = Path(sys.argv[1])
    transcript_path = Path(sys.argv[2])
    if not account_dir.exists():
        print(f"Error: {account_dir} not found")
        sys.exit(1)
    if not transcript_path.exists():
        print(f"Error: {transcript_path} not found")
        sys.exit(1)
    text = transcript_path.read_text(encoding="utf-8", errors="replace")
    memo, spec, version = apply_onboarding(account_dir, text)
    print(f"Applied onboarding -> {version}")
    print(f"  memo: {account_dir / version / 'memo.json'}")
    print(f"  spec: {account_dir / version / 'agent_spec.json'}")


if __name__ == "__main__":
    main()
