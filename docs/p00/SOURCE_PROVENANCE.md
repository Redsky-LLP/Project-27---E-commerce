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
| Application remote URL | https://github.com/Redsky-LLP/Project-27---E-commerce.git | developer-verified |
| Final tested commit | `14e174a8a731e456e355d2a8ec9430087cd51ab9` | developer-verified |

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

## Final evidence reconciliation — 17 December 2026

| Item | Value | Evidence classification |
|---|---|---|
| Application branch | main | developer-verified |
| Final tested SHA | `14e174a8a731e456e355d2a8ec9430087cd51ab9` | developer-verified |
| Local and remote SHA match | PASS | developer-verified |
| Repomix expected file count | 27 | developer-verified |
| Repomix packed file count | 27 | developer-verified |
| Selected source coverage | 100% | developer-verified |
| Repomix SHA-256 | `039b22ac74b76fb76fe83a15e3efa5e441f54dbe269dc2b5b563fe1e4977f5b1` | developer-verified |
| Manifest hash comparison | PASS | developer-verified |
| Remote GitHub Actions | Reported successful | developer-reported |
| Independent reviewer verification | PENDING | outstanding |
| Approved instructions repository URL and SHA | UNAVAILABLE | outstanding |

### Existing final evidence

- Exact tested source: https://github.com/Redsky-LLP/Project-27---E-commerce/commit/14e174a8a731e456e355d2a8ec9430087cd51ab9
- GitHub Actions workflow: https://github.com/Redsky-LLP/Project-27---E-commerce/actions/runs/49850127664
- PostgreSQL smoke test job: https://github.com/Redsky-LLP/Project-27---E-commerce/actions/runs/49850127664/job/153606814389
- Local validation report: artifacts/p00/validation-14e174a8a731.md
- Local execution logs: artifacts/p00/validation-14e174a8a731.log
- Local Repomix snapshot: artifacts/p00/repomix-p00-14e174a8a731.json
- Local coverage manifest: artifacts/p00/repomix-manifest-14e174a8a731.json

The final tested revision and its existing evidence remain unchanged.

Subsequent documentation-only reconciliation commits must be distinguished
from the exact application revision previously tested. They must not be
represented as independently tested revisions.

Reviewer accessibility and independent source-first verification remain
outstanding under P00-GAP-002.

The supplied governance archive checksums are not substitutes for the
approved instructions repository Git SHA.
