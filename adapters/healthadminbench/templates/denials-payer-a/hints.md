ACTION SYNTAX (coordinate / screenshot mode):
- Click: click_coord(x, y) | Type: type_text("value") | Scroll: scroll(0, ±pixels) | Navigate: navigate_to("url")
- Always click a field before typing. Use type_text() to enter values — do NOT use fill() or select().
- Dates: click the CENTER of the date text field once, then immediately type_text("MM/DD/YYYY") as a full string.
  Do NOT click individual day/month/year segments — click once in the middle of the field.
- Dropdowns: click_coord to open, then click_coord on the desired option in the list that appears below.
- VISIBILITY: A button must be fully visible on screen before clicking. If it is cut off at the bottom edge,
  scroll down to bring it fully into view first — especially for Submit, Save, and Next buttons.

DOCUMENT TRANSFER:
- Download all required documents in EMR BEFORE navigating to any payer or fax portal.
- To open a document: click the "View →" button on the RIGHT side of the document row.
  Do NOT click the document name/title — that does nothing.
- On the viewer page, click Download. Then click "< Back" EXACTLY ONCE to return to the referral/denial page.
  Clicking back a second time takes you to the worklist and you will lose your place.
- Downloaded documents are automatically tracked and appear in the "Available Documents from EMR"
  section inside payer portals and the fax portal.
- If a required document is missing from that section: it was not downloaded — scrolling will not help.
  Return to EMR, download the missing document, then re-open the portal.
- Do NOT click "Choose Files" buttons — those open OS dialogs the agent cannot use.

MULTI-PORTAL WORKFLOW:
- Gather all information and download all documents in EMR before leaving for a payer portal.
- Navigate to the payer portal via: "Start Appeal" button (denials) or the Coverages tab portal link (worklist).
- Never navigate back mid-form — progress will be lost.
- After portal submission, use "Return to EMR" to navigate back, then add a note with the confirmation number.

EMR DENIALS:
- You START on the Denials Workqueue (/emr/denied). Do NOT click "PB Workqueues" — you are already on
  the correct page. The denial list is already visible.
- To open a denial: click the patient NAME (purple/underlined text in the row), OR double-click the row.
  Single-clicking the row body only highlights/selects it — the URL will not change.

Denial workflow — MANDATORY ORDER:
1. Review the denial reason, claim header (payer, amounts, deadline), and line items.
2. [EVALUATED] Click the "Remittance Image" tab → review the EOB and capture all CARC/RARC codes and
   payer remarks. This tab is directly scored. You MUST click it even if you already see denial codes
   elsewhere — the system records navigation, not just your final answer.
3. Click patient inquiry/history links if present to gather additional evidence.
4. Click the Retest tab → scroll to the Documents section → download all required supporting documents
   (click "View →" on each doc row, then Download on the viewer page).
5. Click "Start Appeal" to open the payer portal.

After returning from the payer portal:
- Add Follow-up Task (if required): click "Add Follow-up Task", enter a date (MM/DD/YYYY), select a
  reason from the dropdown, click Schedule Follow-up.
- Select Triage Disposition: click the dropdown to open it, then click the desired option.
- Type a triage note with key findings and rationale.
- CRITICAL: Once you start filling in the triage form, do NOT click any other tab — clicking a tab
  clears the note field. Type your note and click Submit Disposition immediately.

PAYER A:

Eligibility check:
- Click "Member Eligibility" tab → fill Member ID, First Name, Last Name, DOB → submit.
- Results show general plan info only (plan name, effective date, copay, deductible).
  There is no CPT-specific exclusion lookup — confirming the plan type is sufficient.

Search existing authorizations (dashboard → "Search Authorizations"):
- Enter Member ID → Search → check auth number, status, procedure, and expiration date.

Submit prior authorization (dashboard → "Submit Authorizations"):
1. Provider: enter name → lookup.
2. Request Type: select from dropdown.
3. Patient: enter name → lookup by Member ID + DOB.
4. Diagnoses: enter each ICD-10 code → Add (repeat for all).
5. Servicing provider: enter name.
6. CPT codes: enter each code → Add (repeat for all).
7. Clinical indication: enter text.
8. Attach docs: scroll to "Available Documents from EMR" → click "+ Attach" next to each required doc.
9. Submit → capture confirmation ID → return to EMR and add note.

Look up / dispute a claim (Appeals tab):
- Enter member/claim ID → Search → click claim row to view detail.
- To dispute: click "Dispute Claim" → fill Contact Name and Supporting Rationale → attach docs →
  Submit → capture the Dispute Confirmation Number.

Return to EMR:
- The "Return to EMR" button appears on: eligibility results, claim detail, and auth confirmation screens.
- It does NOT exist on the login page (/payer-a/login). If you end up there (logged out), use
  navigate_to("http://localhost:3002/emr/denied/<ID>") to return directly.
