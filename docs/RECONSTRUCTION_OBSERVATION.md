# Reconstruction observation: case ACR-INAYA-001

Status: observed once; not a confirmed bug or submitted upstream issue.

Environment: Inaya Sovereign Drive, BNB Smart Chain Testnet, browser wallet, Windows.

Steps observed:
1. A synthetic plain-text file was registered under ACR-INAYA-001.
2. The tester entered this tracking ID and tried RECONSTRUCT.
3. A red message beginning with "Security check" appeared. The screenshot is cropped; the full message is unavailable.
4. Reconstruction of a separate JSON file under ACR-INAYA-002 worked, and a local comparison returned MATCH.

Expected: authorized recovery of the original file when prerequisites are met.
Actual: plain-text recovery did not complete in the recorded attempt.
Unknowns: exact message, vault key consistency, chain/account state and root cause. No security vulnerability is established.

Suggested follow-up: repeat only an authorized retrieval with the correct account and original vault passkey; capture the full error without secrets; share reproducible steps with the project through its approved reporting channel if the issue persists. Do not disclose keys, passwords or sensitive payloads.
