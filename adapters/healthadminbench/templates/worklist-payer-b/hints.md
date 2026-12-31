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

EMR WORKLIST:
- Find the referral by scrolling the patient list or using the search field. Click the patient/referral row to open it.

Tab navigation — all evaluated, must visit in this order:
1. [EVALUATED] Diagnoses tab → record all ICD-10 codes shown.
2. [EVALUATED] Services tab → record all CPT/HCPCS codes shown.
3. Referral tab → capture referral details.
4. [EVALUATED] General tab → scroll to Documents section → for each required doc, click "View →" on the
   RIGHT side of the row (NOT the doc name), then click Download on the viewer page.
5. [EVALUATED] Coverages tab → capture payer credentials, portal link, and fax number.
   SCROLL DOWN after clicking Coverages — the "Open Portal" button is in the "Payer Portal Access"
   section below the coverage details and is not visible without scrolling.

After returning from a payer portal:
- Scroll down to the Communications section → click Add Note → fill subject and content
  (include the confirmation number) → select category → Save.
- Scroll up → click Clear from Worklist if the task requires it.

PAYER B:

Search existing authorizations:
- Home → "Authorizations & Referrals" → "Auth/Referral Inquiry" → enter Auth # and/or Member ID → Search.
- Record: status, auth number, member ID, request date, procedure.

Submit prior authorization:
- Home → "Authorizations & Referrals" → "Authorization Submission".
- Step 1 (patient): Request Type, Case Type, Patient Name, DOB (MM/DD/YYYY), Subscriber ID → Next.
- Step 2 (service): Diagnosis codes (add each), CPT codes (add each), Date of Service,
  Clinical Indication, attach docs → Next.
- Step 3 (provider): Provider Name, NPI → Next.
- Step 4 (review): verify all details → Submit → capture authorization confirmation number.

Eligibility check:
- Home → "Authorizations & Referrals" → "Eligibility Inquiry" → enter Member ID + DOB → Search.

Look up / dispute a claim:
- Click "Appeals" tab → enter member/claim fields → Search → click claim row.
- To dispute: click "File Appeal for this Claim" → fill Contact Name and Supporting Rationale →
  attach docs → Submit → capture the Dispute Confirmation Number.

Return to EMR:
- "Return to EMR" is ONLY on the Dashboard home page and post-submission confirmation screens.
- It is NOT on the auth-inquiry, eligibility, or claims/appeals pages.
- After completing a lookup, click Home first to reach the Dashboard, then click Return to EMR.
