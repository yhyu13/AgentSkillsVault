#!/usr/bin/env python3
"""Check a first-session event record. Decisions apply to the dated session only."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

AMOUNTS = (
    "fixed_cost_minor", "cost_per_guest_minor", "committed_funding_minor",
    "hard_gross_spend_cap_minor", "max_exposure_minor",
)
TARGETS = ("attendance_target_pct", "completion_target_pct", "return_target_pct")
COMMITMENTS = ("venue", "guest", "permission")


def whole(value):
    return type(value) is int and value >= 0


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def moment(value):
    if not filled(value):
        return None
    try:
        val = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return val if val.utcoffset() is not None else None


class EventCheck:
    def __init__(self, record, stage, as_of, event_path):
        self.record = record
        self.stage = stage
        self.as_of = as_of
        self.event_path = event_path
        self.record_dir = event_path.parent
        self.errors = []
        self.gaps = []
        self.run_gaps = []
        self.budget = None
        self.event_date = None
        self.event_end = None

    def timestamp(self, field, value, required=False):
        if value is None:
            if required:
                self.gaps.append(f"{field} is pending")
            return None
        parsed = moment(value)
        if parsed is None:
            self.errors.append(f"{field} must be an ISO 8601 date and time with timezone")
        return parsed

    def confirmation(self, field):
        item = self.record.get(field)
        if not isinstance(item, dict) or item.get("status") not in ("confirmed", "pending"):
            self.errors.append(f"{field}.status must be confirmed or pending")
            return {}
        if item["status"] == "pending":
            self.gaps.append(f"{field} evidence is pending")
            return item

        if not filled(item.get("evidence")):
            self.errors.append(f"{field}.evidence is required for confirmed status")
        scoped_date = self.timestamp(f"{field}.for_event_date", item.get("for_event_date"), True)
        checked_at = self.timestamp(f"{field}.verified_at", item.get("verified_at"), True)
        expires = self.timestamp(f"{field}.expires_at", item.get("expires_at"))
        if scoped_date and self.event_date and scoped_date != self.event_date:
            self.gaps.append(f"{field} evidence belongs to a different event date")
        if checked_at and (checked_at > self.as_of or (self.event_date and checked_at > self.event_date)):
            self.gaps.append(f"{field} verification is dated after the decision or event")
        if expires and expires < self.as_of:
            self.gaps.append(f"{field} evidence has expired")
        elif expires and self.event_end and expires < self.event_end:
            self.gaps.append(f"{field} evidence will expire before the event ends")
        if expires and checked_at and expires < checked_at:
            self.errors.append(f"{field}.expires_at precedes verification")
        return item

    def check_schedule(self):
        event = self.record
        self.event_date = self.timestamp("event_date", event.get("event_date"), True)
        self.event_end = self.timestamp("event_end", event.get("event_end"), True)
        if self.event_date and self.event_end and self.event_end <= self.event_date:
            self.errors.append("event_end must follow event_date")
        cutoff = self.timestamp("rsvp_cutoff", event.get("rsvp_cutoff"), True)
        if self.event_date and cutoff and cutoff >= self.event_date:
            self.errors.append("rsvp_cutoff must precede event_date")
        if self.event_date and self.as_of > self.event_date:
            self.gaps.append("event_date has already passed")
        if self.stage == "invite" and cutoff and self.as_of >= cutoff:
            self.gaps.append("the RSVP window has already closed")
        if cutoff and self.as_of < cutoff:
            self.run_gaps.append("the RSVP window has not closed")
        return cutoff

    def check_seats(self, venue, cutoff):
        event = self.record
        seats, minimum = event.get("seat_cap"), event.get("minimum_to_run")
        seats_valid = whole(seats) and seats > 0
        minimum_valid = seats_valid and whole(minimum) and 1 <= minimum <= seats
        if not minimum_valid:
            self.errors.append("require positive integers 1 <= minimum_to_run <= seat_cap")

        for field, capacity in (("venue.max_seats", venue.get("max_seats")),
                                ("host_capacity", event.get("host_capacity"))):
            if capacity is None:
                self.gaps.append(f"{field} is pending")
            elif not whole(capacity) or capacity == 0:
                self.errors.append(f"{field} must be a positive integer or null")
            elif seats_valid and seats > capacity:
                self.errors.append(f"seat_cap exceeds {field}")

        registrations = event.get("registrations")
        if not isinstance(registrations, dict) or not whole(registrations.get("confirmed")):
            self.errors.append("registrations.confirmed must be a nonnegative integer")
            return
        count = registrations["confirmed"]
        if seats_valid and count > seats:
            self.errors.append("registrations.confirmed exceeds seat_cap")
        if minimum_valid and count < minimum:
            self.run_gaps.append("registrations.confirmed is below minimum_to_run")

        for_date = self.timestamp("registrations.for_event_date", registrations.get("for_event_date"))
        counted = self.timestamp("registrations.counted_at", registrations.get("counted_at"))
        if not for_date or not counted:
            self.run_gaps.append("current-session RSVP count evidence is pending")
        if for_date and self.event_date and for_date != self.event_date:
            self.run_gaps.append("the RSVP count belongs to a different event date")
        if counted and (counted > self.as_of or (cutoff and counted < cutoff)):
            self.run_gaps.append("the RSVP count was not closed within the decision window")
        if self.stage == "run":
            self.check_rsvp_evidence(registrations, for_date, counted)

    def check_rsvp_evidence(self, registrations, for_date, counted):
        reference = registrations.get("evidence")
        if not filled(reference):
            self.run_gaps.append("attach an aggregate RSVP ledger for this event")
            return
        path = Path(reference)
        try:
            resolved = (self.record_dir / path).resolve(strict=True)
            if path.is_absolute() or not resolved.is_relative_to(self.record_dir):
                raise ValueError("RSVP ledger must be a relative path inside the event folder")
            if resolved.samefile(self.event_path):
                self.run_gaps.append("RSVP ledger must be separate from the event record")
                return
            ledger = json.loads(resolved.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, RuntimeError):
            self.run_gaps.append("RSVP ledger is unreadable or outside the event folder")
            return
        valid = isinstance(ledger, dict) and (
            whole(ledger.get("confirmed"))
            and ledger["confirmed"] == registrations["confirmed"]
            and for_date is not None and moment(ledger.get("for_event_date")) == for_date
            and counted is not None and moment(ledger.get("counted_at")) == counted
        )
        if not valid:
            self.run_gaps.append("RSVP ledger does not match the declared date, close time and count")

    def check_money(self):
        event = self.record
        known = True
        for key in AMOUNTS:
            value = event.get(key)
            if key not in event or (value is not None and not whole(value)):
                self.errors.append(f"{key} must be a nonnegative integer or null")
                known = False
            elif value is None:
                self.gaps.append(f"{key} is pending")
                known = False
        if not known or not whole(event.get("seat_cap")):
            return

        gross = event["fixed_cost_minor"] + event["seat_cap"] * event["cost_per_guest_minor"]
        funding = event["committed_funding_minor"]
        if funding > 0:
            self.confirmation("funding")
        net = max(0, gross - funding)
        gross_cap = event["hard_gross_spend_cap_minor"]
        net_cap = event["max_exposure_minor"]
        self.budget = {
            "currency": event.get("currency"), "cost_at_capacity_minor": gross,
            "hard_gross_spend_cap_minor": gross_cap, "committed_funding_minor": funding,
            "exposure_minor": net, "max_exposure_minor": net_cap,
        }
        if gross > gross_cap:
            self.gaps.append("gross spending exceeds the approved gross cap")
        if net > net_cap:
            self.gaps.append("net exposure exceeds the approved exposure cap")

    def result(self):
        record = self.record
        if not isinstance(record, dict):
            self.errors.append("event record must be a JSON object")
        else:
            cutoff = self.check_schedule()
            approvals = {key: self.confirmation(key) for key in COMMITMENTS}
            self.check_seats(approvals["venue"], cutoff)
            self.check_money()
            if not filled(record.get("event_name")):
                self.errors.append("event_name must contain text")
            if not filled(record.get("currency")) or not re.fullmatch("[A-Z]{3}", record["currency"]):
                self.errors.append("currency must be a three-letter uppercase code")
            owners = record.get("owners")
            for role in ("host", "partner_liaison", "operations"):
                if not isinstance(owners, dict) or not filled(owners.get(role)):
                    self.errors.append(f"owners.{role} needs an accountable person or role")
            metrics = record.get("metrics")
            if not isinstance(metrics, dict):
                self.errors.append("metrics must be an object")
            else:
                sample, seats = metrics.get("min_observed"), record.get("seat_cap")
                if not whole(sample) or sample == 0 or (whole(seats) and sample > seats):
                    self.errors.append("metrics.min_observed must be positive and fit the seat cap")
                for field in TARGETS:
                    val = metrics.get(field)
                    if not whole(val) or val > 100:
                        self.errors.append(f"metrics.{field} must be an integer from 0 to 100")
        pending = self.gaps + self.run_gaps
        return {
            "stage": self.stage,
            "errors": self.errors,
            "pending": pending,
            "blocking_at_stage": {"draft": [], "invite":self.gaps, "run":pending}[self.stage],
            "budget": self.budget,
        }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("event", type=Path)
    p.add_argument("--stage", required=True, choices=("draft", "invite", "run"))
    p.add_argument("--as-of", help="Replay a decision at this ISO 8601 time with timezone. Defaults to current time.")
    args = p.parse_args()
    as_of = datetime.now(timezone.utc) if args.as_of is None else moment(args.as_of)
    if as_of is None:
        p.error("--as-of must include a timezone")
    try:
        record = json.loads(args.event.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        p.exit(2, f"Could not read event JSON: {exc}\n")
    result = EventCheck(record, args.stage, as_of, args.event.resolve()).result()
    print(json.dumps(result, ensure_ascii=True, indent=2))
    if result["errors"]:
        return 2
    return 1 if result["blocking_at_stage"] else 0


if __name__ == "__main__":
    sys.exit(main())
