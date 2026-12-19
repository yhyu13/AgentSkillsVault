# Decision guide for a pilot season

## Fit the commitment to the evidence

When interviews keep returning to one decision, test it with an object people can handle or a document they can compare. If interest centers on introductions, use a small introduction circle with a shared object and a next step. Choose an affordable event capable of showing whether members will gain the intended benefit.

Confirm partner claims at the level they will be published. Record who confirmed the name, place, date, expertise, photo permission, access rules and financial terms. Evidence can be a dated email, signed scope or organizer’s dated site check. For a collector scenario, describe documents and open evidence gaps. Treat authentication, valuation and purchase decisions as separate scopes.

## Define the measurements before invitations

| Measure | Calculation | What an action might look like |
|---|---|---|
| Attendance | Checked-in confirmed attendees / confirmed RSVPs once closed. Log walk-ins separately. | If attendance is low while artifact completion is high, ask about scheduling and invitation fit. |
| Useful output | Attendees with the agreed artifact / all checked-in attendees. Record only artifact presence if the content is private. | If few complete a card, simplify the exercise or reserve time to write. |
| Intent to return | Explicit yes within the chosen window / all checked-in attendees. Show yes, no and unknown counts. | Close the response window before interpreting it. Verify intent through actual return at the next event. |
| Cost | Gross outlay against the gross limit, net exposure against the net limit. | Confirm funding and revise the event if either budget fails. |

Example for a small local pilot: minimum 6 attendees, 75% attendance, 70% completion, 50% return intent, within both approved limits and all open consent or safety issues resolved. With 12 confirmations, 9 attend, 7 complete a card and 5 explicitly say yes: report 9/12, 7/9 and 5/9. Small samples are directional. When the sample is too small or records are missing, report insufficient evidence or apply the organizer’s agreed stop rule. Give the recommendation an owner and date.

## Event record and decision time

Every timestamp uses ISO 8601 with timezone, such as `2027-01-10T14:00:00+08:00`. The start (`event_date`), end (`event_end`) and RSVP cutoff belong to one session. When a date changes, reconfirm the venue, facilitator, permissions and funding and get a current RSVP count. Fill `for_event_date` with the session date these commitments actually cover, `verified_at` with the verification time, and `expires_at` when the commitment has a stated end of validity. If it has one, make sure it covers the planned session end. A quote acceptance deadline is a separate term. Retain or link the acceptance that the organizer can inspect. After the RSVP cutoff record `registrations.confirmed`, `registrations.counted_at` and `registrations.for_event_date` for the new session. Save a fresh aggregate JSON report from the closed RSVP ledger, with `for_event_date`, `counted_at` and `confirmed`. Link it in `registrations.evidence` as a path inside the event folder. The script compares report fields with the event record. Store the underlying names in a controlled location and have the organizer verify the count. Expressions of interest never count as confirmations. `--as-of` replays a decision at a specified time.

Currency is a three-letter code and amounts use integer minor units. For example, 180000 is CNY 1800.00. The checker estimates `fixed_cost_minor + seat_cap × cost_per_guest_minor` at full capacity, then verifies two separately approved limits. Record guaranteed funds collected or documented for this event in `committed_funding_minor` and attach the scoped evidence in `funding`. Zero allows a test without committed external revenue. If the organizer specifies a single amount as both the spending limit and maximum exposure, record it in both fields. An unknown amount is `null`. A draft with unknowns can exit successfully and still report unresolved gaps.

Exit 0 means the requested stage’s record checks passed. Exit 1 means a readiness requirement in that stage remains open. Exit 2 means the inputs are invalid. A formal invitation needs evidence valid for the selected date. Run-stage also checks the final RSVP count and cutoff. The owner still reads the evidence, confirms rights and makes the decision. Keep private contact or consent records in the organizer’s controlled store.
