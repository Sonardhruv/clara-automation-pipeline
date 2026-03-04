### Changes

**Company Name**
- Old: ACME HVAC Services
- New: hours are now 7am to 6pm Monday through Friday

**After Hours Flow**
- Old: Greet caller, determine if emergency, collect name phone and address for emergencies, attempt transfer to on-call
- New: we now have a backup number if the primary transfer fails: 555-0199

**Office Hours Flow**
- Old: are Monday through Friday, 8am to 5pm Eastern Time
- New: are now 7am to 6pm Monday through Friday, same timezone Eastern

**Business Hours**
- Old: Monday, Tuesday, Wednesday, Thursday, Friday 08:00-17:00 Eastern
- New: Monday, Tuesday, Wednesday, Thursday, Friday 07:00-18:00 Eastern

**Services Added**
- Drain
- Electrical
- Electrical Work
- drain cleaning
- to include electrical work

**Services Removed**
- Account ID: ACME-001
Company: ACME HVAC Services

We are a full-service HVAC company
- Cooling
- Heating
- Installation
- Maintenance
- Plumbing
- Repair

**Emergency Definition**
Added:
- burst pipe
- sewage
- sewage backup
Removed:
- carbon monoxide
- flood
- gas leak
- no AC
- no ac
- no heat
- water leak

**Emergency Routing Rules**
- Old: to our 24/7 on-call technician
- New: fails: 555-0199

**Non-Emergency Routing Rules**
- Old: to our 24/7 on-call technician
- New: fails: 555-0199

**Call Transfer Rules**
- Old: {
  "default": "our 24/7 on-call technician"
}
- New: {}

**Integration Constraints**
Removed:
- We use our existing phone system for transfers
