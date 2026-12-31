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

EMR DME ORDERS:
- You START on the DME Orders page (/emr/dme). Find the patient in the list and click the patient name to open the referral.

Tab navigation inside a DME referral:
1. [EVALUATED] Orders tab → Active sub-tab (shown by default):
   - Record the prescription details and DME supplier name + fax number.
   - Click "View →" on the Prescription row → Download on the viewer page → click "< Back" once.
2. [EVALUATED] Chart Review tab → download required clinical documents:
   - Click "View →" on Face-to-Face Evaluation → Download → "< Back".
   - Click "View →" on History and Physical → Download → "< Back".
   These are the only 3 required documents (all others are distractors):
   1. Prescription (from Active sub-tab)  2. Face-to-Face Evaluation  3. History and Physical
3. Notes tab → used after faxing to record confirmation (see below).

DME Fax Portal workflow:
1. From the Active sub-tab, click "Open DME Fax Portal".
2. Click "New Fax".
3. Enter Recipient Name (the DME supplier name from the Active sub-tab).
4. Fax Number: copy EXACTLY as shown, including the "1-" prefix (e.g. 1-800-555-0198).
   One wrong digit fails the task.
5. Scroll to "Available Documents from EMR" → click "+ Attach" next to each of the 3 required docs.
   Do NOT click "Choose Files" — that opens an OS dialog the agent cannot use.
6. Verify all 3 docs show "✕ Remove" (= attached), then click Send.
7. Click "Return to EMR" to go back to the referral.

After returning from fax portal:
- Click the Notes tab → fill Subject and Content (include the fax confirmation number) → click Sign.
- Click "Clear from Worklist" (top right) if the task requires it.

If a required doc is missing from "Available Documents from EMR":
- It was not downloaded. Return to EMR, download the missing doc, then re-open the fax portal.
