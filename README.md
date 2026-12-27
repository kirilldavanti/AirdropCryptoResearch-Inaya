# AirdropCryptoResearch – Inaya Storage QA Toolkit

Independent, offline Python toolkit for checking the integrity of synthetic files manually uploaded to and recovered from Inaya Network's testnet. This is a standalone adaptation of our V2.5.2 research module, not an official Inaya integration.

## Capabilities

- SHA-256 and byte-length checks against a recorded baseline.
- Distinct synthetic Unicode, XML and PNG fixtures; no batch or automated uploads.
- Local manifest with manual upload, reward observations and verification history.
- JSON, CSV and Markdown QA reports.
- Standard library only, no wallet access, signing, network calls or automated claims.

## Quick start

Python 3.12 recommended. From the repository root:

```powershell
python -m unittest -v test_inaya_storage_tester
python -m research.inaya_storage_tester --prepare ACR-INAYA-004
```

The generated test file is in `InayaTest/test004_unicode.txt`. Manually upload it using the testnet dApp with asset tracking ID `ACR-INAYA-004`, if permitted by the service. Recover the file to a separate directory; use only synthetic data. Do not select the original file as the recovered file.

```powershell
python -m research.inaya_storage_tester --record-upload ACR-INAYA-004
python -m research.inaya_storage_tester --verify ACR-INAYA-004 "InayaRecovered/test004_unicode.txt"
python -m research.inaya_storage_tester --report
```

Use `--reports-folder` and `--test-folder` to choose local directories. The command `--init` registers existing files test001.txt, test002.json and test003.csv as post-upload local baselines, not evidence of their bytes at upload time. A clean checkout contains no user data or historic manifest. The test suite creates isolated temporary fixtures.

The optional `--observe-reward COUNT ESTIMATE` records a manual dashboard observation according to the observed historical campaign rule (0.01 per upload, capped at 0.30); it does not fetch current rules, verify eligibility or prove allocation.

See [QA results](docs/QA_RESULTS.md) and [reconstruction observation](docs/RECONSTRUCTION_OBSERVATION.md). Historical results are user-reported and not reproduced against the live service by the offline suite.

## Limitations

Matching hashes and sizes provide evidence of local byte integrity, not independent proof of remote provenance, encryption strength, blockchain security or future token distribution. Local hash times are not network performance measurements. No mainnet allocation or monetary gain is verified. No official endorsement is implied.

Never commit private keys, seed phrases, vault passwords, personal wallet/account data, local config files, downloaded files or unsanitized reports. Only use authorized, legitimate test cases.

Licensed under MIT (see repository LICENSE).
