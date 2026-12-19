---
name: private-club-launch
description: "Build a first-season operating plan for a small, curated private members’ club or craft and collecting salon. Use when a founder wants to turn a case video or brand reference into a pilot event, member invitation, partner readiness decision, and repeat-attendance plan."
metadata:
  version: '1.2.1'
---

# Launch a private members’ club

Define a benefit that members can experience in one session, then use the pilot to learn whether it earns a second session. Adapt the sequence to the user's city, budget, audience and available hosts. For an A12 or Paris couture request, consult [the source case](references/paris-case.md). Treat it as a reference for the experience and report proposed operating decisions as proposals.

## Convert the reference into a member benefit

Record one line for each borrowed idea with the observed timestamp or source, the useful mechanism, and the local decision it informs. For example, a fitting in a salon demonstrates that a practitioner can help someone make a choice for a specific occasion. A local demo can preserve that mechanism with a different object and practitioner. A video can document what its publisher presents. Keep the current availability and relationship status of any named partner in the event's own record.

Describe the offer through a person, a problem and an observable result. “People choosing their first collectible can compare two condition reports and name what they still need to ask the seller” is testable. “Exclusive access to the best” supplies neither a member outcome nor a test. Pick one situation that prospective members actually face. If demand is unclear, ask about a recent decision they found difficult, the evidence they lacked and the next occasion they could attend. Use repeated answers to choose the first theme.

## Design the first event

Set the feasible seat count from confirmed space, host coverage and budget. Use the smallest of those limits and any cap requested by the organizer. Gather per-event fixed costs, per-attendee costs, the hard gross spend limit, the net exposure limit and the minimum count to run. Check gross cost at full capacity even when subsidies cover part of it. Subtract only documented funds committed for the current event when calculating net exposure. An unconfirmed cost remains unknown. Capture what the organizer can revise before spending: seats, scope, venue or funding.

Give the practitioner one object or comparison to lead. Ask each attendee to choose for their own situation, name the evidence used, and take home their next question. Reserve time for people to exchange observations, then give them a clear option to join the follow-up. A single organizer may cover several roles if the workload is feasible. Give named leads to hosting, partner liaison and participant operations, and note who can cover a cancellation. Use the [session kit](templates/session-kit.md) for the invitation, run of show and member choice card.

## Decide readiness and preserve agency

Separate draft readiness, readiness to send an invitation and readiness to run. While venue, facilitator, terms or access are pending, you can interview members, prepare drafts or run a tabletop rehearsal with clearly labeled sample records. Move to confirmed wording after the responsible partners verify the intended date, scope and permissions. Verify that permissions cover the activity through its scheduled end. When the schedule changes, re-confirm commitments and obtain RSVPs for the new session. Where no expert is available, propose a peer-led comparison of documented samples and describe the facilitator accordingly. When attendance or funding falls below the organizer’s minimum, shrink the event, secure explicit coverage, or reschedule.

Record only the contact details and preferences needed for the session. Collect separate choices for later contact and public use of photos or quotes. Set a retention period and a contact for withdrawal. When someone withdraws, stop using their details for follow-up or subsequent public use and remove unneeded records. Record commercial interests and access limits in the brief. Draft outreach for the user to send, and use the supplied permissions for any actual sending, spending or enrollment.

Fill the [event record](templates/event.json) for an event the team might operate. Run the [event checker](scripts/check_event.py) with Python 3. It reports structural errors separately from missing evidence. Before opening, record the final RSVP total using the [aggregate ledger template](templates/rsvp-ledger.json). Keep the ledger beside the event record and use its relative path. A clean result supports the decision. The named owner still checks the evidence and authorizes the action.

```powershell
python <skill-dir>/scripts/check_event.py event.json --stage draft
```

```powershell
python <skill-dir>/scripts/check_event.py event.json --stage invite
python <skill-dir>/scripts/check_event.py event.json --stage run
```

## Decide the next session

Before invitations go out, define what counts as attendance, a completed member output and intent to return. Set the minimum useful sample and thresholds to match the pilot’s stakes. Record counts, denominators and how many people have yet to reply. Keep uncertainty visible in a small pilot. Use the [decision guide](references/decision-guide.md) to test metrics, adjust one assumption and choose to repeat, revise or stop.

Return a one-page launch brief, the next actions with owners and dates, a workable event plan, the invite draft if requested, and the reason behind every pending readiness item. For a request scoped to one artifact, deliver that artifact with the decisions it needs.
