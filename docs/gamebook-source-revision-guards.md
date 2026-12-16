# Historical gamebook revisions

Superseded grade records remain immutable and auditable; they are not production acceptance evidence. The revision registry records corrected research outcomes separately. New gamebook research scope receipts use the digest of the parsed CSV inventory. No lock timestamp, forecast hash, or production weight is changed.

The hosted source-reconciliation call uses grading-only mode, so it never
generates or applies new lessons or refreshes model-facing book summaries.
Existing strictly chronological lessons may still produce research shifts.
New gamebook rows remain explicitly ineligible for production acceptance.
