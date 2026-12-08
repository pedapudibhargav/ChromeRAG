# Redacted export of private commits

These ten commits exist only in the author's private history. Each `<hash>.patch` file here is the output of
`git format-patch -1 --stdout <hash>` (git 2.50.1, Apple Git-155) with the redactions listed below. All other
bytes are unchanged. Author and committer for every commit: Bhargava Chary Peddapudi (email redacted).

**The redacted patches will not apply cleanly where hunks are omitted** (only `cf380e5`). The SHA-256 values
below are for the original, unredacted `git format-patch` output. The editor can verify them, and the
original commit hashes, against the private repository on request.

## Redaction rules applied

- Email addresses (`From:` header and `Co-Authored-By:` trailer) are replaced by `<redacted-email>`. The
  surrounding angle brackets are replaced along with the address.
- The identifier of a third-party coding tool's model route is replaced by `<redacted-model-id>`. This
  occurs once, in `3b4f43d`. The judge model families (GPT, Grok, Gemini) and the ids
  `gpt-5.6-luna` and `gemini-4-argon-medium` are kept: they are already in the public repository, and they
  identify the judges.
- A hunk that could reveal private rater data is replaced by `[hunk omitted: rater privacy, N lines]`, where
  N is the number of hunk body lines removed. The `diff --git`, `---/+++` and `@@` lines are kept; the `index` lines of the omitted rater-file hunks are replaced (see "Further redactions").
- Hunks with third-party page HTML or text would be replaced by `[hunk omitted: third-party page content, N lines]`.
  None was found. The only page-related text is in the judge files in `3b4f43d`: short reasons written by the
  judges (at most 282 characters, with no page HTML), already public.
- The patch stat lines (`N files changed ...`) are kept as in the original.

## Commits

| Commit | Author date | Committer date | Subject | Parent | Files touched | Redacted or omitted, and why |
|---|---|---|---|---|---|---|
| 3b4f43ded687b6e8a942c713edda6feb2898b132 | 2026-11-02T19:21:25-08:00 | 2026-11-02T19:21:25-08:00 | Human set: AI judge verdicts (GPT, Grok, Gemini) frozen before any human rating | 850cf98d7ee6499244b79f48e546638c0cfb8129 | A `evaluations/2026-11-final/results/human_set_ai_judges/{gemini,gpt,grok}.json`, A `.../{gemini,gpt,grok}.progress.jsonl` | 2 emails. The `"model"` value in `grok.json` is replaced by `<redacted-model-id>` because it names the coding tool used as the access route. The public file carries a neutral label (`grok-4.5 (medium reasoning), run through a third-party agent tool`). The other five files are byte-identical to the public `main` versions. |
| 841867c0fb5244c478f04e4c28a9afe0c01a0c16 | 2026-11-02T22:13:45-08:00 | 2026-11-02T22:13:45-08:00 | Protocol: rating app layout, word counts hidden from raters | 3b4f43ded687b6e8a942c713edda6feb2898b132 | M `evaluations/2026-11-final/PROTOCOL.md` | 2 emails. |
| f7f99f4b3b244898e8709a9b9be3ca776efd9ca2 | 2026-11-02T22:35:46-08:00 | 2026-11-02T22:35:46-08:00 | Protocol: three smaller parts with shared anchor pages; rater-chosen names replaced by codes before release | 841867c0fb5244c478f04e4c28a9afe0c01a0c16 | M `evaluations/2026-11-final/PROTOCOL.md` | 2 emails. |
| f00d5d5336e716f24cd8477b051e87caf3504d98 | 2026-11-02T23:15:57-08:00 | 2026-11-02T23:15:57-08:00 | Protocol: careless-rating rule fixed before any rating | f7f99f4b3b244898e8709a9b9be3ca776efd9ca2 | M `evaluations/2026-11-final/PROTOCOL.md` | 2 emails. |
| c93d0e4ba22ce9bd23548898ca44660dd63c3e3a | 2026-11-02T23:29:27-08:00 | 2026-11-02T23:29:27-08:00 | Protocol: task explanation and practice notes for raters | f00d5d5336e716f24cd8477b051e87caf3504d98 | M `evaluations/2026-11-final/PROTOCOL.md` | 2 emails. |
| 1a6c1e602993268b3bd5fe2dbe0ba8f6c06f5114 | 2026-11-02T23:29:42-08:00 | 2026-11-02T23:29:42-08:00 | Protocol: correct the tally of practice-note picks | c93d0e4ba22ce9bd23548898ca44660dd63c3e3a | M `evaluations/2026-11-final/PROTOCOL.md` | 2 emails. |
| 6da13d2b1d1c8cf3e2134d01450fd73f36374e92 | 2026-11-03T22:53:49-08:00 | 2026-11-03T22:53:49-08:00 | Protocol: difference highlighting in the rating app | 1a6c1e602993268b3bd5fe2dbe0ba8f6c06f5114 | M `evaluations/2026-11-final/PROTOCOL.md` | 2 emails. |
| 99c6612a0b36b66267ecae03da2c1aff825a939d | 2026-11-20T13:10:38-08:00 | 2026-11-20T13:10:38-08:00 | Revision rows harness: front matter, extra WCXB test rows, jusText and BoilerPy3 scoring, speed | 6da13d2b1d1c8cf3e2134d01450fd73f36374e92 | A `poc/revision_rows.py` | 2 emails. |
| 54477c557d5815e852878761f2fe9a0c0d69f02b | 2026-11-20T15:39:54-08:00 | 2026-11-20T15:39:54-08:00 | Feature-group ablation: reproduction note and row definitions in the Markdown | f1cfe67ad7235784e51db326c609d400729b52a0 | M `poc/feature_group_ablation.py` | 2 emails. |
| cf380e5d6076bc508a381582eb160e462331757d | 2026-11-20T13:55:53-08:00 | 2026-11-20T13:55:53-08:00 | Human ratings: drop start and end times from public files; protocol wording | 0e79f8e86a4daa3e368e74d6763fb4b8a8476168 | M `evaluations/2026-11-final/PROTOCOL.md`, M `evaluations/2026-11-final/human_set_ratings/README.md`, M `evaluations/2026-11-final/human_set_ratings/rater-0{1..5}.json` | 2 emails. Five hunks were omitted for rater privacy, 8 lines each, one per `rater-0N.json`: they held each rater's rating-session start and end times (removed in this commit for data minimisation). The `PROTOCOL.md` and `README.md` hunks are kept, except one phrase in `PROTOCOL.md` (see "Further redactions"). |

## SHA-256 of the original, unredacted `git format-patch -1 --stdout <hash>` output

| Commit | SHA-256 (original) | SHA-256 (redacted file in this folder) |
|---|---|---|
| 3b4f43d | `c8beef53823d0a7a1a336467760c681cde983eb4d2e74435fd389a4b31950fba` | `b0ecece7f6d5b0df64a9db68e82ebe5260b2357b18faf0c1814b37b54e1e07ca` |
| 841867c | `a6206701ba748a1ddb8090807984eef2dcdec8739c61f6200ada1974c146cfc1` | `ebe6d438859434e0250145ad1531acc2987cce088d8379d0f1d0f9facdaf78b9` |
| f7f99f4 | `de365ad60e171f56466113fc18011f9f1a9caed9c83393a63744a43146398c75` | `befb17e5159731485c49533b9ea9b71543da93601263e3febb9dbf75f05fbf20` |
| f00d5d5 | `4f11ca6071af26cca3265aeb3c808855306092c362f876c01fc146134a75fc6c` | `54bad55b34f2277cb4dc7071ec7b402441b08d023afa3e6d19b1aaa552e07e55` |
| c93d0e4 | `5f243b74e03d9e4e1b94017b0f10f0ac5de818eca565e9e378cc4c8e40c94556` | `73ac1d29bdfd2345804f5033d1c6a0d38a4fcdbe432256f96aa0180ef69d0e05` |
| 1a6c1e6 | `3941788f0520ae1e0222ff8b626875b5d8965d8f373977763732c997e2678133` | `0abb3cf63a7fcfddf8c4ffadd9da2a6ec6eec17390a4d8db4451b4f60dc275b5` |
| 6da13d2 | `31f4830ffe479a6c1f5b9fa3a51ed57a047cdd75e229703c66f2ec510a6003c5` | `5868eb8a92b1c9d21ea876ffdfacd732ebf269318bf90389db88ce0f38c44cfd` |
| 99c6612 | `539662d03824963dd9fbc1db20c04789e442cc135dc306f9160af0cac8e5f1db` | `2fe17d8abd18fb9481e5120ba9819432cd560b2883c104c1ea68ddb531035c12` |
| 54477c5 | `b91ce2b0634558eae5f3750c0419ffc00d85d3534d1a9b8550d836daa0cd95f5` | `0c0962e3be0530f79aa38f96ea8d907f4bd2111b1aabfa5bd8aa13d5a384ee59` |
| cf380e5 | `1f4c978157378caf0317a436c7768d17561961c13abbc3b000b29fd422126e76` | `86b991cb19704c923137439d187adead8a28e327e19af7cb06a3f2d539b86cfc` |

The `git format-patch` output ends with the git version string, so another git version gives different bytes
and a different hash. To check, run `git format-patch -1 --stdout <hash> | shasum -a 256` with git 2.50.1
(Apple Git-155) in the private repository. The commit hashes can be checked on any git version.

## What cannot be re-run independently

These commits record dates, protocol amendments, judge verdicts and scripts. Their timestamps come from the
author's machine and are not independently attested. The pre-specified ablation rule and the evidence for its
date are in `ABLATION_RULE.md`.

## Further redactions (2026-12-07, after the export)

- cf380e5: the phrase naming who ran the network safety check is replaced, as in the public protocol's editorial note of 2026-11-20.
- cf380e5: the `index` lines of the omitted rater-file hunks are replaced by `index <redacted> (rater file)`.
The SHA-256 values above are of the original, unredacted patches.
