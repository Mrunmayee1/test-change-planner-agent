# Change plan for BOOK-142

- **Ticket:** Update booking flow for spec v2: seat hold time, promo rules, confirmation email, refunds
- **Spec:** `booking_spec_v2.pdf` | **Campaign:** BookIt Regression (synthetic)
- **Detected mode:** add_tests, edit_tests
- **Summary:** create 4 | update 3 | retire 0 | skipped 3 | unchanged 6 | needs review 1
- **Estimated cost to write (live mode, rough):** ~757 input + ~1610 output tokens in 3 batch(es)
- **Comments interpreted by:** rules

## REQ-101 Seat selection

- **UPDATE** TC-003, priority medium: "Selected seats are held for 15 minutes." -> "Selected seats are held for 10 minutes."

## REQ-102 Promo codes

- **CREATE** new test, priority high: "A promo code cannot be combined with a gift voucher."

## REQ-103 Accessible seating

- **SKIP (was create)** new test: "Wheelchair-accessible seats are marked on the seat map."
  - skip per Alex Rivera (PM), 2026-03-02: "REQ-103 accessible seating is out of scope for this release."
- **SKIP (was create)** new test: "Accessible seats can only be booked together with a companion seat."
  - skip per Alex Rivera (PM), 2026-03-02: "REQ-103 accessible seating is out of scope for this release."

## REQ-104 Booking confirmation

- **UPDATE** TC-009, priority medium: "The booking reference is 6 characters long." -> "The booking reference is 8 characters long."
- **UPDATE** TC-008, priority medium: "The email contains the booking reference." -> "The email contains the booking reference and seat numbers."
- **SKIP (was retire)** TC-010: "The email contains a QR code."
  - no_retire per Sam Chen (QA lead), 2026-03-04: "REQ-104: keep the old QR code test until the QR decision is confirmed, do not delete it."

## REQ-105 Cancellations and refunds

- **CREATE** new test, priority critical: "A user can cancel a booking up to 24 hours before the event for a full refund."
- **CREATE** new test, priority critical: "Cancelling less than 24 hours before the event shows the message "Refund not available"."
- **CREATE** new test, priority critical: "Refunds are returned to the original payment method."

## REQ-106 (not in this spec)

- **REVIEW** TC-011: "Gift vouchers can be redeemed at checkout."
  - requirement not in this spec; a person should decide

## Decision log (from ticket comments)

1. REQ-103 **skip**, Alex Rivera (PM) 2026-03-02: "REQ-103 accessible seating is out of scope for this release."
2. REQ-105 **skip**, Alex Rivera (PM) 2026-03-02: "REQ-105 refunds can wait until the next release."
3. REQ-104 **no_retire**, Sam Chen (QA lead) 2026-03-04: "REQ-104: keep the old QR code test until the QR decision is confirmed, do not delete it."
4. REQ-105 **restore**, Alex Rivera (PM) 2026-03-06: "Update: REQ-105 refunds are back in scope for this release, priority: critical."
5. REQ-105 **priority** (critical), Alex Rivera (PM) 2026-03-06: "Update: REQ-105 refunds are back in scope for this release, priority: critical."
6. REQ-102 **priority** (high), Alex Rivera (PM) 2026-03-06: "REQ-102 priority: high."

Nothing has been written. Approve this plan to start writing test cases.
