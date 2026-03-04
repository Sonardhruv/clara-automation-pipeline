"""
Generate changelog (changes.md) comparing two memo versions.
Uses difflib for text comparison; structured diff for key fields.
"""

import json
from pathlib import Path
from typing import Any


def _format_value(val: Any) -> str:
    """Format value for display."""
    if isinstance(val, dict):
        return json.dumps(val, indent=2)
    if isinstance(val, list):
        return ", ".join(str(x) for x in val) if val else "none"
    return str(val) if val else ""


def _list_diff(old_list: list, new_list: list) -> tuple[list, list]:
    """Return (added, removed) between two lists."""
    old_set = set(str(x) for x in (old_list or []))
    new_set = set(str(x) for x in (new_list or []))
    added = sorted(new_set - old_set)
    removed = sorted(old_set - new_set)
    return added, removed


def compare_memos(old_memo: dict, new_memo: dict) -> list[str]:
    """
    Compare two memos and return markdown changelog lines.
    """
    lines = ["### Changes", ""]

    # Scalar / simple comparisons
    comparisons = [
        ("Company Name", "company_name"),
        ("Account ID", "account_id"),
        ("Office Address", "office_address"),
        ("After Hours Flow", "after_hours_flow_summary"),
        ("Office Hours Flow", "office_hours_flow_summary"),
    ]
    for label, key in comparisons:
        old_val = _format_value(old_memo.get(key))
        new_val = _format_value(new_memo.get(key))
        if old_val != new_val:
            lines.append(f"**{label}**")
            lines.append(f"- Old: {old_val or 'N/A'}")
            lines.append(f"- New: {new_val or 'N/A'}")
            lines.append("")

    # Business hours
    old_bh = old_memo.get("business_hours") or {}
    new_bh = new_memo.get("business_hours") or {}
    old_bh_str = f"{_format_value(old_bh.get('days'))} {old_bh.get('start', '')}-{old_bh.get('end', '')} {old_bh.get('timezone', '')}".strip()
    new_bh_str = f"{_format_value(new_bh.get('days'))} {new_bh.get('start', '')}-{new_bh.get('end', '')} {new_bh.get('timezone', '')}".strip()
    if old_bh_str != new_bh_str:
        lines.append("**Business Hours**")
        lines.append(f"- Old: {old_bh_str or 'N/A'}")
        lines.append(f"- New: {new_bh_str or 'N/A'}")
        lines.append("")

    # Services
    old_services = old_memo.get("services_supported") or []
    new_services = new_memo.get("services_supported") or []
    added_svc, removed_svc = _list_diff(old_services, new_services)
    if added_svc or removed_svc:
        lines.append("**Services Added**")
        for s in added_svc:
            lines.append(f"- {s}")
        if not added_svc:
            lines.append("- none")
        lines.append("")
        lines.append("**Services Removed**")
        for s in removed_svc:
            lines.append(f"- {s}")
        if not removed_svc:
            lines.append("- none")
        lines.append("")

    # Emergency definition
    old_em = old_memo.get("emergency_definition") or []
    new_em = new_memo.get("emergency_definition") or []
    added_em, removed_em = _list_diff(old_em, new_em)
    if added_em or removed_em:
        lines.append("**Emergency Definition**")
        if added_em:
            lines.append("Added:")
            for e in added_em:
                lines.append(f"- {e}")
        if removed_em:
            lines.append("Removed:")
            for e in removed_em:
                lines.append(f"- {e}")
        lines.append("")

    # Emergency routing
    old_er = old_memo.get("emergency_routing_rules") or []
    new_er = new_memo.get("emergency_routing_rules") or []
    if old_er != new_er:
        lines.append("**Emergency Routing Rules**")
        lines.append(f"- Old: {_format_value(old_er)}")
        lines.append(f"- New: {_format_value(new_er)}")
        lines.append("")

    # Non-emergency routing
    old_nr = old_memo.get("non_emergency_routing_rules") or []
    new_nr = new_memo.get("non_emergency_routing_rules") or []
    if old_nr != new_nr:
        lines.append("**Non-Emergency Routing Rules**")
        lines.append(f"- Old: {_format_value(old_nr)}")
        lines.append(f"- New: {_format_value(new_nr)}")
        lines.append("")

    # Call transfer rules
    old_tr = old_memo.get("call_transfer_rules") or {}
    new_tr = new_memo.get("call_transfer_rules") or {}
    if old_tr != new_tr:
        lines.append("**Call Transfer Rules**")
        lines.append(f"- Old: {_format_value(old_tr)}")
        lines.append(f"- New: {_format_value(new_tr)}")
        lines.append("")

    # Integration constraints
    old_int = old_memo.get("integration_constraints") or []
    new_int = new_memo.get("integration_constraints") or []
    added_int, removed_int = _list_diff(old_int, new_int)
    if added_int or removed_int:
        lines.append("**Integration Constraints**")
        if added_int:
            lines.append("Added:")
            for i in added_int:
                lines.append(f"- {i}")
        if removed_int:
            lines.append("Removed:")
            for i in removed_int:
                lines.append(f"- {i}")
        lines.append("")

    # Questions or unknowns
    old_q = old_memo.get("questions_or_unknowns") or []
    new_q = new_memo.get("questions_or_unknowns") or []
    added_q, removed_q = _list_diff(old_q, new_q)
    if added_q or removed_q:
        lines.append("**Questions/Unknowns**")
        if added_q:
            lines.append("New unknowns:")
            for q in added_q:
                lines.append(f"- {q}")
        if removed_q:
            lines.append("Resolved:")
            for q in removed_q:
                lines.append(f"- {q}")
        lines.append("")

    if len(lines) <= 2:
        lines.append("No structured changes detected.")
        lines.append("")

    return lines


def generate_diff(old_memo_path: Path, new_memo_path: Path, output_path: Path) -> str:
    """
    Compare two memo files and write changes.md.
    Returns the changelog content.
    """
    old_memo = json.loads(old_memo_path.read_text(encoding="utf-8"))
    new_memo = json.loads(new_memo_path.read_text(encoding="utf-8"))
    lines = compare_memos(old_memo, new_memo)
    content = "\n".join(lines)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
    return content


def main() -> None:
    """CLI entrypoint."""
    import sys
    if len(sys.argv) < 4:
        print("Usage: python generate_diff.py <v1/memo.json> <v2/memo.json> <output/changes.md>")
        sys.exit(1)
    old_path = Path(sys.argv[1])
    new_path = Path(sys.argv[2])
    output_path = Path(sys.argv[3])
    if not old_path.exists():
        print(f"Error: {old_path} not found")
        sys.exit(1)
    if not new_path.exists():
        print(f"Error: {new_path} not found")
        sys.exit(1)
    generate_diff(old_path, new_path, output_path)
    print(f"Saved changelog to {output_path}")


if __name__ == "__main__":
    main()
