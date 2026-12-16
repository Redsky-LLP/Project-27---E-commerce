# P00 source provenance

## Greenfield lineage

| Item | Value | Evidence classification |
|---|---|---|
| Starter artifact | `Fayis_Ecommerce_P00_Baseline_v0.1.0.zip` | artifact-verified |
| Starter SHA-256 | `bbf20c3d75268de2b1b3f94e88d0f87bc012c893108c7a6222835792eea02d5e` | artifact-verified |
| Internal starter manifest | 26/26 listed files matched `SHA256SUMS` | artifact-verified |
| Predecessor Git SHA | NONE — supplied archive had no Git history | artifact-verified |
| Local baseline commit | `2314629ad697aa5bbd2bab8136f724797423978a` | developer-reported |
| Instructions repository URL/SHA | UNAVAILABLE | unavailable |
| Application remote URL | UNAVAILABLE | unavailable |
| Final tested commit | Recorded in the phase-scoped artifact manifest | developer-reported |

The local baseline commit contains the byte-verified starter plus its original
`SHA256SUMS`. Subsequent commits are inspectable relative to that root commit.

## Supplied governance artifacts

| Package | SHA-256 |
|---|---|
| Set 01 v1.0.2 | `4373cd4cd0d0aed58c9015ad346944924c4b5c373ca1b136e4ae4338f2525761` |
| Set 02 v1.0.2 | `cc8a70587b6c488fbfe07ac3fa5a7620b84e82fe1a3ee2c8af34496fd8f56532` |
| Set 03 v1.0.2 | `7ad64211948774f32f46348e11a74ec0f51c86be64a7db009409745ca7cb52e8` |
| Set 04 v1.0.2 | `1475e8505852b7ad7753ad1f3b2adf25119d2cca18d5f83df1a0fa6919cc7718` |
| Synthetic HTML v1.0.2 | `5501255496979cfebbe41fb5f6252c61bcff586d433f2b116860e1b79ccd166d` |

All internally listed files in Sets 01–04 passed their supplied checksums. The
hashes identify local artifacts and are not substitutes for the unavailable
approved instructions Git SHA.

## Runtime pins

| Component | Pin | Observed local version |
|---|---|---|
| Python image | `python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016` | Python 3.12.16, linux/amd64 |
| PostgreSQL image | `postgres:17@sha256:2c8b5bd9fc09bfde001dd6a6f7cd19294a20be098d555b64c945a1de8a233a49` | PostgreSQL 17.12, linux/amd64 |
| Python dependencies | Exact versions in `requirements.txt` | Verified during image build |
| CI checkout action | `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` | v4.2.2 commit pin |

Actual build IDs and tool versions belong in `VALIDATION_EVIDENCE.md` and the
post-commit artifact manifest.
