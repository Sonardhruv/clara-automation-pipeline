"""
Extract account memo from transcript or Fireflies chat.txt format.
Never hallucinates - adds unknown items to questions_or_unknowns.
Supports both full transcripts and chat-only contact info.
"""

import json
import re
from pathlib import Path
from typing import Any

# Regex for contact info (from chat format)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\d{3}-\d{3}-\d{4}")

# Fireflies chat line format: "11:18:43 From BP : content"
CHAT_LINE_RE = re.compile(r"\d{2}:\d{2}:\d{2}\s+From\s+\w+\s*:\s*(.+)")

# Capitalized name pattern (e.g. "Shelley Manley")
NAME_RE = re.compile(r"^[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2}$")

# Legacy patterns for full transcripts
PATTERNS = {
    "account_id": [
        r"account\s*(?:id|#)?\s*[:\-]?\s*([A-Za-z0-9\-_]+)",
        r"client\s*(?:id|#)?\s*[:\-]?\s*([A-Za-z0-9\-_]+)",
        r"(?:^|\s)([A-Za-z0-9]+-[A-Za-z0-9\-]+)(?:\s|$|,)",
    ],
}


def company_name_to_account_id(company_name: str) -> str:
    """
    Convert company name to consistent account ID.
    "Ben's Electric" -> BENS-ELECTRIC
    """
    if not company_name or not company_name.strip():
        return ""
    # Remove special chars except spaces, lowercase for processing
    s = re.sub(r"[^\w\s-]", "", company_name, flags=re.IGNORECASE)
    s = re.sub(r"\s+", "-", s.strip())
    s = re.sub(r"-+", "-", s)  # collapse multiple hyphens
    return s.upper().strip("-") if s else ""


def parse_chat_content(text: str) -> list[str]:
    """Extract content lines from Fireflies chat.txt format."""
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = CHAT_LINE_RE.match(line)
        if m:
            lines.append(m.group(1).strip())
        else:
            # Fallback: use entire line if no timestamp (plain transcript)
            if "From" not in line or ":" not in line:
                lines.append(line)
            else:
                # "From X : content" without timestamp
                parts = line.split(" : ", 1)
                if len(parts) == 2:
                    lines.append(parts[1].strip())
    return lines


def is_chat_format(text: str) -> bool:
    """Detect if text is Fireflies chat format."""
    return bool(CHAT_LINE_RE.search(text))


def extract_from_chat(text: str) -> dict[str, Any]:
    """
    Extract memo from chat.txt content (contact info only).
    Company = longest non-email, non-phone line.
    Contact person = capitalized name pattern.
    """
    lines = parse_chat_content(text)
    unknowns = []

    # Email and phone
    emails = []
    phones = []
    other_lines = []
    for line in lines:
        if EMAIL_RE.fullmatch(line.strip()):
            emails.append(line.strip())
        elif PHONE_RE.fullmatch(line.strip()):
            phones.append(line.strip())
        else:
            # Check for embedded email/phone
            em = EMAIL_RE.search(line)
            ph = PHONE_RE.search(line)
            if em:
                emails.append(em.group(0))
            if ph:
                phones.append(ph.group(0))
            clean = re.sub(EMAIL_RE.pattern, "", line)
            clean = re.sub(PHONE_RE.pattern, "", clean).strip()
            if clean and len(clean) > 1:
                other_lines.append(line.strip())

    contact_email = emails[0] if emails else ""
    contact_phone = phones[0] if phones else ""

    # Company = longest non-email, non-phone line
    # Contact person = capitalized name pattern (e.g. "Shelley Manley")
    company_name = ""
    contact_person = ""
    candidates = [l for l in other_lines if not EMAIL_RE.search(l) and not PHONE_RE.search(l)]
    candidates = [l for l in candidates if l and l != contact_email and l != contact_phone]

    # First identify contact person (name pattern)
    for c in candidates:
        if NAME_RE.match(c):
            contact_person = c
            break
    # Company = longest line that is not the contact person
    remaining = [c for c in candidates if c != contact_person]
    if remaining:
        company_name = max(remaining, key=len)

    account_id = company_name_to_account_id(company_name)

    # Build unknowns - only contact/operational fields we care about
    if not company_name:
        unknowns.append("company_name missing")
    if not contact_person:
        unknowns.append("contact_person missing")
    if not contact_phone:
        unknowns.append("contact_phone missing")
    if not contact_email:
        unknowns.append("contact_email missing")
    unknowns.extend([
        "business hours missing",
        "services supported missing",
        "emergency routing rules missing",
        "office address missing",
    ])

    return {
        "account_id": account_id,
        "company_name": company_name,
        "contact_person": contact_person,
        "contact_phone": contact_phone,
        "contact_email": contact_email,
        "business_hours": {"days": [], "start": "", "end": "", "timezone": ""},
        "office_address": "",
        "services_supported": [],
        "emergency_definition": [],
        "emergency_routing_rules": [],
        "non_emergency_routing_rules": [],
        "call_transfer_rules": {},
        "integration_constraints": [],
        "after_hours_flow_summary": "",
        "office_hours_flow_summary": "",
        "questions_or_unknowns": unknowns,
        "notes": "",
    }


def extract_from_transcript(transcript_text: str, account_id_hint: str = "") -> dict[str, Any]:
    """
    Extract account memo from transcript.
    Uses chat format parser for chat.txt, legacy parser for full transcripts.
    Never hallucinates.
    """
    text = transcript_text.strip()

    # Prefer chat format when detected
    if is_chat_format(text):
        memo = extract_from_chat(text)
        if account_id_hint and not memo.get("account_id"):
            memo["account_id"] = account_id_hint
        return memo

    # Legacy: full transcript extraction
    return _extract_from_full_transcript(text, account_id_hint)


def _extract_from_full_transcript(text: str, account_id_hint: str) -> dict[str, Any]:
    """Legacy extraction for full transcripts."""
    unknowns = []

    # Try contact extraction first (may appear in full transcripts too)
    emails = EMAIL_RE.findall(text)
    phones = PHONE_RE.findall(text)
    contact_email = emails[0] if emails else ""
    contact_phone = phones[0] if phones else ""
    contact_person = ""
    for m in NAME_RE.finditer(text):
        contact_person = m.group(0)
        break

    company_name = _extract_company_name_legacy(text)
    account_id = _extract_account_id_legacy(text) or account_id_hint
    if not account_id and company_name:
        account_id = company_name_to_account_id(company_name)
    business_hours = _extract_business_hours(text)
    office_address = _extract_address(text)
    services = _extract_services(text)
    emergency_def = _extract_emergency_definition(text)
    emergency_routing = _extract_routing_rules(text, emergency=True)
    non_emergency_routing = _extract_routing_rules(text, emergency=False)
    after_hours = _extract_flow_summary(text, "after[- ]?hours?")
    office_hours = _extract_flow_summary(text, "(?:office|business)\\s*hours?")
    transfer_rules = _extract_transfer_rules(text)
    integrations = _extract_integrations(text)

    if not account_id:
        unknowns.append("account_id missing")
    if not company_name:
        unknowns.append("company_name missing")
    if not contact_person:
        unknowns.append("contact_person missing")
    if not contact_phone:
        unknowns.append("contact_phone missing")
    if not contact_email:
        unknowns.append("contact_email missing")
    if not business_hours["days"] and not business_hours["start"]:
        unknowns.append("business hours missing")
    if not office_address:
        unknowns.append("office address missing")
    if not services:
        unknowns.append("services supported missing")
    if not emergency_def:
        unknowns.append("emergency definition missing")
    if not emergency_routing:
        unknowns.append("emergency routing rules missing")
    if not non_emergency_routing:
        unknowns.append("non-emergency routing rules missing")
    if not after_hours:
        unknowns.append("after hours flow summary missing")
    if not office_hours:
        unknowns.append("office hours flow summary missing")

    return {
        "account_id": account_id,
        "company_name": company_name,
        "contact_person": contact_person,
        "contact_phone": contact_phone,
        "contact_email": contact_email,
        "business_hours": business_hours,
        "office_address": office_address,
        "services_supported": services,
        "emergency_definition": emergency_def,
        "emergency_routing_rules": emergency_routing,
        "non_emergency_routing_rules": non_emergency_routing,
        "call_transfer_rules": transfer_rules,
        "integration_constraints": integrations,
        "after_hours_flow_summary": after_hours,
        "office_hours_flow_summary": office_hours,
        "questions_or_unknowns": unknowns,
        "notes": "",
    }


def _extract_account_id_legacy(text: str) -> str:
    for pat in PATTERNS["account_id"]:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            g = m.group(1) if m.lastindex else m.group(0)
            if g and len(g) > 1:
                return g.strip()
    return ""


def _extract_company_name_legacy(text: str) -> str:
    patterns = [
        r"(?:company|business)\s*(?:name|is)?\s*[:\-]?\s*([A-Za-z0-9\s&'\-\.]+?)(?:\s*\.|$|\n|,)",
        r"(?:we(?:'re| are)\s+)([A-Za-z0-9\s&'\-\.]+?)(?:\s*\.|$|\n|,)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            g = m.group(1).strip()
            if 2 < len(g) < 100 and "am" not in g.lower() and "pm" not in g.lower():
                return g
    return ""


def _extract_business_hours(text: str) -> dict[str, Any]:
    days, start, end, tz = [], "", "", ""
    if re.search(r"Monday\s+through\s+Friday|Mon\s*-\s*Fri", text, re.I):
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    m = re.search(r"(\d{1,2})\s*(?::(\d{2}))?\s*(am|pm)\s*[-–to]+\s*(\d{1,2})\s*(?::(\d{2}))?\s*(am|pm)", text, re.I)
    if m:
        h1, m1, ap1, h2, m2, ap2 = m.groups()
        h1, h2 = int(h1 or 0), int(h2 or 0)
        if "pm" in (ap1 or "").lower() and h1 < 12:
            h1 += 12
        if "pm" in (ap2 or "").lower() and h2 < 12:
            h2 += 12
        start, end = f"{h1:02d}:{int(m1 or 0):02d}", f"{h2:02d}:{int(m2 or 0):02d}"
    tz_m = re.search(r"(EST|EDT|CST|CDT|MST|MDT|PST|PDT|Eastern|Central|Pacific)", text, re.I)
    if tz_m:
        tz = tz_m.group(1)
    return {"days": days, "start": start, "end": end, "timezone": tz}


def _extract_address(text: str) -> str:
    m = re.search(r"(?:address|located at)\s*[:\-]?\s*(\d+[^,\n]+(?:,[^,\n]+)*)", text, re.I)
    return m.group(1).strip() if m else ""


def _extract_services(text: str) -> list[str]:
    kw = ["hvac", "plumbing", "electrical", "maintenance", "installation", "repair", "heating", "cooling"]
    found = {k.title() for k in kw if k in text.lower()}
    m = re.search(r"services?\s*[:\-]?\s*([^.]+)", text, re.I)
    if m:
        for p in re.split(r"[,;]|\s+and\s+", m.group(1)):
            p = p.strip()
            if 2 < len(p) < 50:
                found.add(p)
    return list(found)


def _extract_emergency_definition(text: str) -> list[str]:
    kw = ["no heat", "no ac", "flood", "gas leak", "carbon monoxide", "burst pipe", "sewage"]
    return [k for k in kw if k in text.lower()]


def _extract_routing_rules(text: str, emergency: bool) -> list[str]:
    tag = "emergency" if emergency else "non-emergency"
    m = re.search(rf"{tag}\s+(?:routing|transfer)\s*[:\-]?\s*([^.]+)", text, re.I)
    return [p.strip() for p in re.split(r"[,;]", m.group(1))] if m else []


def _extract_flow_summary(text: str, prefix: str) -> str:
    m = re.search(rf"{prefix}\s*(?:flow|process)?\s*[:\-]?\s*([^.]+)", text, re.I)
    return m.group(1).strip() if m else ""


def _extract_transfer_rules(text: str) -> dict:
    m = re.search(r"transfer\s*(?:rules?|to)\s*[:\-]?\s*([^.]+)", text, re.I)
    return {"default": m.group(1).strip()} if m else {}


def _extract_integrations(text: str) -> list[str]:
    m = re.search(r"integrat(?:e|ion)\s*[:\-]?\s*([^.]+)", text, re.I)
    return [m.group(1).strip()] if m else []


def extract_and_save(transcript_path: Path, output_path: Path, account_id_hint: str = "") -> dict[str, Any]:
    """Read transcript, extract memo, save JSON."""
    text = transcript_path.read_text(encoding="utf-8", errors="replace")
    memo = extract_from_transcript(text, account_id_hint)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(memo, indent=2), encoding="utf-8")
    return memo


def main() -> None:
    import sys
    if len(sys.argv) < 2:
        print("Usage: python extract_account_memo.py <transcript.txt> [output.json] [account_id]")
        sys.exit(1)
    transcript = Path(sys.argv[1])
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else transcript.with_suffix(".memo.json")
    hint = sys.argv[3] if len(sys.argv) > 3 else ""
    if not transcript.exists():
        print(f"Error: {transcript} not found")
        sys.exit(1)
    extract_and_save(transcript, output, hint)
    print(f"Saved memo to {output}")


if __name__ == "__main__":
    main()
