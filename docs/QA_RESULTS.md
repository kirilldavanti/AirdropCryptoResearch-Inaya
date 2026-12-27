# Inaya testnet storage QA – 27 December 2026

## Scope and method

A tester manually used the Inaya Sovereign Drive on BNB Smart Chain Testnet, including account registration, test token faucet, uploads and reconstruction. The original V2.5.2 module recorded local SHA-256 baselines and compared the files selected after recovery. The supplied console output reported 20 passing software unit tests on Windows and a report containing six registered cases, five matches and zero mismatches. The dashboard displayed nine counted uploads; only six cases were registered in that QA report.

## Observed comparisons

| Case | Format | Baseline timing | Bytes | Local hash time (ms) | Outcome |
|---|---|---|---:|---:|---|
| 001 | TXT | After upload | Unknown | Not measured | No successful comparison recorded |
| 002 | JSON | After upload | 99 | 0.142 | MATCH |
| 003 | CSV | After upload | 41 | 0.137 | MATCH |
| 004 | UTF-8 Unicode TXT | Before upload | 76 | 1.274 | MATCH |
| 005 | XML | Before upload | 115 | 0.758 | MATCH |
| 006 | PNG | Before upload | 75 | 5.884 | MATCH |

Total matched bytes: 406. The five successful comparisons showed no size/hash discrepancy. The first file displayed a security check message during reconstruction; cause undetermined. The other three dashboard uploads were not covered by the six-case report.

## Evidence limitations

These are observations from the tester's supplied Windows console logs and screenshots, not an independent replication or audit. The original report paths and account identifiers have been omitted. The downloaded files were not provided for independent re-hashing. Baselines for the first three cases were recorded after the historical uploads. Cases 004–006 have pre-upload local baselines. The CLI explicitly returned remote_provenance_verified=false. Local hash timings exclude network/recovery latency. Sample sizes are tiny; do not generalize to large payloads, encryption security, availability, or overall reliability. No confirmed mainnet reward or monetary gain.

## Next steps

Document the complete reconstruction error for case 001 with secrets redacted; compare the manual workflow for each case; test other file types and representative sizes only within service rules; record end-to-end timings separately.
