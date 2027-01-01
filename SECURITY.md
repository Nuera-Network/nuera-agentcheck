# Security

This library is an offline evaluator, not a security boundary. It trusts the
trace recorder and cannot establish that tools were not called outside a trace.
Only evaluate trusted or appropriately isolated input; do not commit production
traces, credentials or private data.

For a suspected vulnerability, use GitHub's private vulnerability reporting
feature if enabled. Otherwise open a minimal issue asking for a private contact
channel without revealing exploit details or secrets. Include affected versions,
impact and a synthetic reproduction in the private report.
