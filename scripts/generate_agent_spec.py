"""
Generate Retell Agent Draft Spec JSON from account memo.
Uses template-based system prompt; never mentions tools or function calls.
"""

import json
from pathlib import Path
from typing import Any


def _format_list(items: list) -> str:
    """Format list for inclusion in prompt."""
    if not items:
        return "N/A"
    return ", ".join(str(x) for x in items)


def _format_hours(bh: dict[str, Any]) -> str:
    """Format business hours for display."""
    parts = []
    if bh.get("days"):
        parts.append(" ".join(bh["days"]))
    if bh.get("start") and bh.get("end"):
        parts.append(f"{bh['start']}-{bh['end']}")
    if bh.get("timezone"):
        parts.append(bh["timezone"])
    return "; ".join(parts) if parts else "N/A"


def build_system_prompt(memo: dict[str, Any]) -> str:
    """
    Build system prompt from memo.
    Includes business hours flow and after-hours flow.
    Never mentions tools or function calls.
    """
    company = memo.get("company_name") or "[Company Name]"
    bh = memo.get("business_hours", {})
    hours_str = _format_hours(bh)
    services = _format_list(memo.get("services_supported", []))
    emergency_def = _format_list(memo.get("emergency_definition", []))
    emergency_routing = _format_list(memo.get("emergency_routing_rules", []))
    non_emergency_routing = _format_list(memo.get("non_emergency_routing_rules", []))
    transfer_rules = json.dumps(memo.get("call_transfer_rules", {}), indent=2) if memo.get("call_transfer_rules") else "N/A"
    address = memo.get("office_address") or "N/A"
    contact_person = memo.get("contact_person") or "N/A"
    contact_phone = memo.get("contact_phone") or "N/A"
    contact_email = memo.get("contact_email") or "N/A"

    return f"""You are the automated phone receptionist for {company}.

## Business Hours
{hours_str}

## Services Supported
{services}

## Emergency Definition
Situations considered emergency: {emergency_def}

## Office Address
{address}

## Contact
{contact_person} | {contact_phone} | {contact_email}

---

## OFFICE HOURS FLOW
When calling during business hours:
1. Greet the caller professionally
2. Identify the purpose of the call
3. Collect caller name and phone number
4. Route or transfer the call per routing rules
5. If transfer fails, follow fallback protocol (take message, offer callback)
6. Confirm next steps with the caller
7. Ask if there is anything else you can help with
8. Close the conversation politely

Non-emergency routing: {non_emergency_routing}

---

## AFTER-HOURS FLOW
When calling outside business hours:
1. Greet the caller
2. Determine if this is an emergency: {emergency_def}
3. If emergency: collect name, phone, and address immediately
4. Attempt transfer per emergency routing: {emergency_routing}
5. If transfer fails: reassure caller, take full details, escalate per protocol
6. If non-emergency: take message, provide callback timeframe
7. Close the conversation with reassurance

---

## Transfer Rules
{transfer_rules}

---

## Instructions
- Be professional and helpful
- Never mention internal systems, tools, or technical processes to the caller
- Speak naturally as a receptionist would
- Keep responses concise
"""


def build_agent_spec(memo: dict[str, Any], version: str = "v1") -> dict[str, Any]:
    """Build Retell Agent Draft Spec from account memo."""
    company = memo.get("company_name") or "Company"
    account_id = memo.get("account_id") or "unknown"

    agent_name = f"{company} Receptionist"
    system_prompt = build_system_prompt(memo)

    variables = {
        "company_name": company,
        "account_id": account_id,
        "business_hours": _format_hours(memo.get("business_hours", {})),
        "contact_person": memo.get("contact_person") or "",
        "contact_phone": memo.get("contact_phone") or "",
        "contact_email": memo.get("contact_email") or "",
    }

    call_transfer_protocol = (
        "Attempt transfer per routing rules. "
        "If transfer fails: take message with name, phone, callback time. "
        "Offer to have someone call back during business hours."
    )
    transfer_fail_protocol = (
        "Apologize for the inconvenience. "
        "Collect full details: name, phone, address (if emergency), and brief message. "
        "Assure caller someone will follow up."
    )

    return {
        "agent_name": agent_name,
        "voice_style": "professional",
        "system_prompt": system_prompt,
        "variables": variables,
        "call_transfer_protocol": call_transfer_protocol,
        "transfer_fail_protocol": transfer_fail_protocol,
        "version": version,
    }


def generate_and_save(memo_path: Path, output_path: Path, version: str = "v1") -> dict[str, Any]:
    """Load memo, generate agent spec, save JSON."""
    memo = json.loads(memo_path.read_text(encoding="utf-8"))
    spec = build_agent_spec(memo, version)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    return spec


def main() -> None:
    """CLI entrypoint."""
    import sys
    if len(sys.argv) < 2:
        print("Usage: python generate_agent_spec.py <memo.json> [output.json] [version]")
        sys.exit(1)
    memo_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2]) if len(sys.argv) > 2 else memo_path.parent / "agent_spec.json"
    version = sys.argv[3] if len(sys.argv) > 3 else "v1"
    if not memo_path.exists():
        print(f"Error: {memo_path} not found")
        sys.exit(1)
    generate_and_save(memo_path, output_path, version)
    print(f"Saved agent spec to {output_path}")


if __name__ == "__main__":
    main()
