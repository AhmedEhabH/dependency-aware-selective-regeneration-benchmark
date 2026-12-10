# Track 1.1 — V76–V81 research checkpoint

**Recorded 10 December 2026 | RQ1 | Development infrastructure and selector diagnostics, not confirmatory results.**

## Executive decision

Preserve all completed results and the negative cross-repository transfer finding from V74. The official SWE-bench Dev split is a development/calibration source, not a replacement for final Verified evaluation. The original selector contract is not yet reproduced on the new cohort. No model fitting, calibration-label decoding, paid model/embedding requests or Docker runs occurred during V76–V81. No adaptive routing threshold is authorized. Do not dispatch embeddings until candidate equivalence, history availability and oversized input policy have been resolved.

## Research continuity (previously published)

- [V67 multi-objective pilot](https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark/tree/6a1ba8d7f3b075f8a2e13a7b639b4460d8c54b70/track11-research-archive/continuations/V67): 19 tasks, 95 assignments. The five arms are exploratory; repair-only metrics below exclude shared selection overhead. Native-like is not a fully unrestricted agent.

| Policy | Resolved | Repair tokens | USD | API response seconds | Response + evaluation seconds |
|---|---:|---:|---:|---:|---:|
| NATIVE_LIKE | 9/19 | 1,041,564 | 0.373318 | 401.61 | 660.79 |
| SOFT | 8/19 | 1,059,539 | 0.381860 | 825.65 | 1083.77 |
| HARD_COMMON | 9/19 | 1,044,262 | 0.376678 | 479.07 | 807.16 |
| HARD_COMPACT | 8/19 | 273,673 | 0.080818 | 333.78 | 658.23 |
| ADAPTIVE_COMPACT | 9/19 | 895,031 | 0.297922 | 332.91 | 683.44 |

Adaptive-compact and Native-like both resolved 9/19; this does not establish noninferiority. Adaptive-compact repair tokens were 14.07% lower, repair cost 20.20% lower, API response time 17.11% lower, but cumulative response+evaluation time was 3.43% higher. Hard-compact saved 73.72% repair tokens but resolved 8/19. Full developer E2E latency is not measured. Shared selection and policy-specific costs must be included in the main study; use the original V67 boundary tables rather than infer full-system efficiency here.

- [V68–V71.2 closeout](https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark/tree/8b387c4081c4ede68233d104fccc1863029ad28b/track11-research-archive/continuations/V68-V71_2-closeout): 28 recovered historical SWE tasks (10 development candidates, 18 seen exploratory); DEV10 size-only baseline Brier 0.308913 versus fixed 0.25. Historical 323 real-commit proxy cases had 58 positives and 265 negatives, 47 empty selected sets; these are not SWE-bench reference outcomes.
- [V72–V74 closeout](https://github.com/AhmedEhabH/dependency-aware-selective-regeneration-benchmark/tree/abc043e2d01302e0fc201cd613da64604b35856d/track11-research-archive/continuations/V72-V74-closeout): 122 task-level numeric fields from 10,734 candidate rows; V74 reproduced 323/323 scopes and 5/5 thresholds with 282 upstream fits and 47 threshold searches. Nested historical Brier for Size+Signals 0.137305 versus gated prior 0.141997. Nested repository holdout Brier 0.159850 versus 0.128548 (+24.35% error), despite AUC 0.696655 versus 0.566213. Django CMS→Saleor mean predicted full coverage 0.440277 versus 29/149 observed (0.194631). Frozen-feature provenance remains uncleared. Cross-repository reconstruction changes the coverage target (51 positives, not 58); V73/V74 are not paired same-target comparisons. No model adopted. V75 publication confirmed previously at commit `abc043e2d01302e0fc201cd613da64604b35856d`.

## V76 — bounded historical reconciliation

500 historical Verified IDs, 227 previously eligible, 47 exact matches to known used cases (DEV10=10, SEEN18=18, PILOT19=19), 180 held pending role/exposure evidence. Remaining 273 are outside historical eligibility, not necessarily permanently ineligible. Earlier V27 provisional queue 20 from 217 remaining candidates did not establish admission. 13,740 names seen; 431 potential metadata paths, no content opened; no clipping/listing errors reported. The later old role split was Real-commit, not SWE-bench. Do not use it as a Verified role ledger.

## V77–V78 — official Dev and role freeze

Official Dev revision `e48e2bd1e9fecd5bbd641e9414ac59da9f2e69f6` ([dataset](https://huggingface.co/datasets/princeton-nlp/SWE-bench/tree/e48e2bd1e9fecd5bbd641e9414ac59da9f2e69f6)), downloaded 1,382,594 bytes; SHA256 `d758d54540aa4140d0274ed0cc93b8288aa6f323c3c603e2557e7666a47fc41b`. Only instance_id, repo, base_commit and problem_statement projected. Raw parquet contains evaluator columns and remains private. Two local 500-ID rosters match byte-for-byte; this is not independent official membership verification. Parent/issue comparisons cover only 227 eligible Verified rows. No detected exact cross-pool ID match, 199 rows without detected exact-match flags, 26 held (20 duplicate-parent, 6 duplicate-issue flags). V49 local metadata contained 30 exact SWE ID mentions, not proof of exposure. No global contamination clearance.

| Repository | Dev total | Development | Calibration | Hold |
|---|---:|---:|---:|---:|
| marshmallow-code/marshmallow | 9 | 6 | 3 | 0 |
| pvlib/pvlib-python | 63 | 33 | 16 | 14 |
| pydicom/pydicom | 56 | 33 | 17 | 6 |
| pylint-dev/astroid | 31 | 18 | 9 | 4 |
| pyvista/pyvista | 16 | 9 | 5 | 2 |
| sqlfluff/sqlfluff | 50 | 34 | 16 | 0 |
| Total | 225 | 133 | 66 | 26 |

Role assignment was explicitly approved in V78; no task authorized for training yet. Twelve preselected development pilot tasks (two per repository), zero repository-name overlap with the local Verified roster. This creates a cross-repository generalization problem; official Dev is not human-validated Verified. Preserve the 66 calibration rows and all 500 Verified IDs; no pilot replacement or outcome-driven selection. Calibration is not an independent final test.

## V79–V80 — parent and lexical inventory

12/12 shallow parent snapshots acquired by public Git, no checkout or target code execution. 9,195 tree entries, 2,287 regular Python files, 2 symlinks, 0 submodules; 1,036 provisional candidate file incidences totaling 21,011,346 bytes. Net disk change 178,573,312 bytes (170.30 MiB), not measured network transfer. Git objects can include other objects delivered by server. Full ancestry/history not measured. V80 reused those sources: 0 AST parse failures, 15 files with zero nonblank code units, 1,019 positive-BM25 file incidences; Top-5 source bytes 3,344,475 (not tokens). 14,934 code-unit incidences, 14,839 sum of per-task unique unit counts, 12,998 globally unique units, 25,463,722 global unique unit bytes. Global deduplication reduces unit incidences by 1,936 (12.96%), not necessarily the same fraction of cost. Original research tokenizer (lexical), BM25 and code-unit extractor verified; raw UTF-8 corpus and provisional filter are not the original lane-selector contract.

## V81 — historical tokenizer and oversized code inputs

Historical embedding model `qwen/qwen3-embedding-8b`, provider DeepInfra; historical batch limit 32,760 local tokens; maximum previously planned batch 24,716. Verified 27 historical manifest files and 3 source contracts. Tokenizer SHA256 `9c5ae00e602b8860cbd784ba82a8aa14e8feecec692e7076590d014d7b7fdafa`; original lane selector SHA256 `575ca7fa7d0550bfc5a93ea6f59fad5f2082c94a6b46f7e7f6dd0f9c7624b656`. Historical run19 and plan31 SHA256 values in private receipt. No truncation or padding, no new network request or payload dispatch. V81 checks exact V80 unit identities. Counts use original local tokenizer with special tokens, not provider-billed usage or live context limits.

| Metric | Value |
|---|---:|
| Globally unique code units | 12,998 |
| Global unique code tokens | 6,384,183 |
| Query tokens (12) | 5,684 |
| Code + query local tokens | 6,389,867 |
| Code token median / p95 | 125 / 1,058 |
| Maximum code unit | 638,504 tokens / 2,725,654 bytes |
| Oversized unique units | 11 (0.08463%) |
| Tokens in oversized units (full lengths, not excess alone) | 2,195,980 (34.40%) |
| Within-limit code units / tokens | 12,987 / 4,188,203 |
| Maximum / historical limit | 19.49× |

| Repository | Candidate incidences | Sum of per-task unique units | Sum of per-task code tokens | Oversize unit incidences | Max unit tokens |
|---|---:|---:|---:|---:|---:|
| marshmallow-code/marshmallow | 28 | 619 | 109,988 | 0 | 8,320 |
| pvlib/pvlib-python | 88 | 971 | 528,103 | 0 | 13,450 |
| pydicom/pydicom | 135 | 1,287 | 2,459,627 | 7 | 638,504 |
| pylint-dev/astroid | 203 | 2,784 | 582,532 | 0 | 17,164 |
| pyvista/pyvista | 219 | 5,153 | 1,885,989 | 4 | 49,586 |
| sqlfluff/sqlfluff | 363 | 4,025 | 1,070,986 | 0 | 11,523 |

Repository totals are **not globally deduplicated**: 6,637,225 code tokens across per-task unique units vs 6,384,183 globally. Four of twelve tasks contain oversized units (two pydicom, two pyvista). All 12 queries fit the historical batch limit. The eleven units account for 34.40% of unique code tokens; an oversized unit is not a valid historical batch by itself. A purely arithmetic old-rate estimate at USD 0.01 per million tokens is USD 0.06389867 for all unique code + query tokens, or USD 0.04193887 for the within-limit subset + queries; neither is a dispatchable plan, current price, final cost cap, cache-credit estimate or measured spend. Never silently discard the 11 units; doing so changes candidate representations. No claim of savings or accuracy from splitting yet.

## Resources and evidence boundary

Windows test counts per execution: V76 9/9, V77 11/11, V78 6/6, V79 27/27, V80 36/36, V81 42/42; repeated tests across kits must not be counted as independent validations. Sum of measured Python stage time 489.944 s; PowerShell 501.262 s (from console receipts, includes user confirmation where applicable). Not wall time across calendar days and not repair latency. PyArrow 16.1.0, Git 2.49.0.windows.1 for V79–V81. No provider RAM/VRAM, true TTFT, prefill latency or decode throughput measured. No final selector predictions or reference coverage labels for DEV12. No accuracy, calibration or adaptive policy superiority claim from V76–V81.

## Next gates (proposed, not authorized)

1. Inspect the pinned source review (`select_bm25.py`, `run19.py` and `plan31.py` excerpts), reconcile actual lane universe and corpus with V79/V80; re-count if changed. Test historical equivalence on already-seen inputs, not protected labels.
2. Establish parent-only ancestry and history provenance. Freeze a general oversized-input handling rule before labels (e.g. exact token-aware chunking, overlap and file aggregation), compare against historical unchanged behavior on feasible units; explicitly record any methodological variant. Check cache compatibility and current provider limits separately. Do not use cost-only pruning as a hidden change to candidate universe.
3. Seal an exact DEV12 feature plan, with BM25, Dense, SIP and RM-CSS signals, true local token counts, full overhead and separate acquisition budget. New paid requests require a separate authorization. Evaluate reference coverage only after features are sealed, under a separate evaluator boundary.
4. Expand only after feasibility and cost audit; develop on 133 role-frozen cases subject to admission, keep 66 calibration cases separate. Use grouped repository-aware validation, a simple prior/size baseline, Brier/log loss, discrimination, calibration and risk–coverage with uncertainty; no repeated tuning on calibration data. Final Verified evaluation remains untouched and separately frozen. RQ2 matched policies and RQ3 adaptive comparison remain pending; no change to RQs or approved budget. If transfer is inadequate, abstain from Hard rather than assert a calibrated probability.

## Files and validation

`STAGE_RESULTS.csv`, `REPOSITORY_AGGREGATES.csv`, `AGGREGATE_METRICS.json`, `SOURCE_RECEIPTS.csv` and `PUBLIC_SHA256SUMS.txt`. Source receipt ZIP SHA256/CRC and all five adjacent chain links checked during assembly; counts and ordinal/repository joins verified. These are derived aggregate summaries of supplied receipts, not independent reruns on Windows. Private raw receipts, task metrics, local paths, full source review, unit hashes, issue text, evaluator content and vectors are not included in the public allowlist. Original receipt hashes enable local verification; full reconstruction still needs the private Windows workspace. Publication prepared, not executed in this package build.
