# V42 — Report-level scientific analysis

Date: 2026-11-30. Exploratory only. No new model calls or Docker runs.

## Behavioral outcomes

| Model | Selector | Resolved / assigned | Graded | Repair tokens | Repair USD | Warm tokens | Warm USD | Incremental tokens | Incremental USD | Warm USD/resolved |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| QWEN | BM25 | 6/18 | 12 | 553,439 | 0.175611 | 553,439 | 0.175611 | 553,439 | 0.175611 | 0.029269 |
| QWEN | DENSE_K5 | 4/18 | 16 | 421,181 | 0.131692 | 425,647 | 0.131737 | 2,820,919 | 0.155690 | 0.032934 |
| QWEN | SIP | 3/18 | 12 | 107,763 | 0.037074 | 344,160 | 0.111570 | 344,160 | 0.111570 | 0.037190 |
| QWEN | RMCSS | 5/18 | 16 | 178,899 | 0.057591 | 419,762 | 0.132132 | 2,815,034 | 0.156084 | 0.026426 |
| CLAUDE | BM25 | 9/18 | 13 | 884,914 | 1.863612 | 884,914 | 1.863612 | 884,914 | 1.863612 | 0.207068 |
| CLAUDE | DENSE_K5 | 12/18 | 15 | 677,073 | 1.475770 | 681,539 | 1.475815 | 3,076,811 | 1.499767 | 0.122985 |
| CLAUDE | SIP | 8/18 | 11 | 172,552 | 0.424024 | 408,949 | 0.498519 | 408,949 | 0.498519 | 0.062315 |
| CLAUDE | RMCSS | 7/18 | 12 | 283,822 | 0.671660 | 524,685 | 0.746200 | 2,919,957 | 0.770153 | 0.106600 |

Warm assumes an existing code-vector index; incremental charges actual fresh missing-code embeddings to Dense and RM-CSS. SIP standalone uses the issue plus candidate inventory, not embeddings (V35 offline20.sip). BM25 uses local compute with no paid selection. Counterfactual per-model/arm charges are not summed as actual invoice. Known fresh shared selection plus repair expenditure: $4.93552848, excluding uncertain SIP/repair 429 charges.

## Coverage and repair

| Reference coverage | Assigned | Graded | Resolved | Success / assigned |
|---|---:|---:|---:|---:|
| FULL | 80 | 73 | 52 | 65.00% |
| PARTIAL | 28 | 24 | 1 | 3.57% |
| ZERO | 36 | 10 | 1 | 2.78% |

Exceptions: django-12419 Qwen RM-CSS (zero reference coverage, no P2P); django-14631 Claude BM25 (50% reference coverage, P2P pass). Reference-file coverage is retrospective, not a generation or adaptive-policy feature.

## Paired correctness (RM-CSS against baseline)

| Model | Baseline | Wins | Losses | Ties | Exact McNemar p (unadjusted) |
|---|---|---:|---:|---:|---:|
| QWEN | BM25 | 1 | 2 | 15 | 1.0000 |
| QWEN | DENSE_K5 | 3 | 2 | 13 | 1.0000 |
| QWEN | SIP | 2 | 0 | 16 | 0.5000 |
| CLAUDE | BM25 | 1 | 3 | 14 | 0.6250 |
| CLAUDE | DENSE_K5 | 0 | 5 | 13 | 0.0625 |
| CLAUDE | SIP | 2 | 3 | 13 | 1.0000 |

No superiority or equivalence/noninferiority established. Models and arms share tasks; pooled rates are descriptive.

## Resources and regressions

144 parser containers, 107 repair containers, 107 grading containers (start receipts). 54 resolved, 53 graded unresolved, 37 ungraded terminal failures. Across graded attempts: F2P 142/233, P2P 8043/8108. Among 128 preservation-applicable assignments, 97 graded, 91 preserve all P2P; six graded regressions (Qwen Dense 4, RM-CSS 2). 46/128 resolved in preservation-applicable subset. Counts are repeated test incidences, not independent tests. Parser wall sum 6732.889 s; repair evaluation 1623.049 s; grading 530.873 s; stage wall 9031.862 s. Client peak RSS 153.973 MiB; max observed repair container peak 391.344 MiB. Provider memory and native timing unavailable.

## Recovery diagnostics and next gates

90 not resolved; 30 with NEED_FILE (29 outside scope, 26 reference hits); 42 failures meet proposed observable trigger (no applicable patch or explicit outside-scope NEED_FILE). Across all assignments 43 trigger, including one already-resolved case. Not a recovery success claim; hidden test outcomes and reference coverage must never trigger deployment decisions.

RQ1: RM-CSS micro recall 57.69% vs BM25 matched 53.85% and Dense matched 42.31% at 33 selected file incidences. SIP micro F1 59.57% exceeds RM-CSS 50.85%; SIP has smaller scope (21). No best-single-signal superiority proven.
RQ2: Existing experiment compares selectors under Hard Scoped Context and Write, not Native/Soft/Hard. Next preflight should isolate read context from write enforcement, with same model, parent, task, budget and tool access where possible. Do not call the current one-shot restricted-context baseline unrestricted Native. A matched native/soft/hard comparison needs a separately sealed protocol, an honest executable contract, and separate budget approval.
RQ3: Adaptive policy selection not tested. Use this cohort only for development, freeze features/decision rule before evaluation on disjoint tasks, compare with strongest fixed policy, account for selector cost. Recovery is supplementary.

## Reproduce

Run `python -S analyze42.py` inside this directory. It verifies seven pinned SAFE ZIPs, rehashes the 144-row V40.2 ledger, joins all V41 outcomes and usage to that ledger, checks coverage/grade summaries, and emits ANALYSIS.json and ATTEMPTS.csv. No API, Docker, source repository access, or paid calls.

Limitations: report-level verification only; raw patches, test logs and checkpoint bytes remain in the Windows workspace. No independent regrade or independent human semantic review. Public benchmark training exposure unknown, post-selection baseline extension exploratory. Joint selection wall time not identifiable by arm; do not claim complete per-arm end-to-end latency. Billing incomplete; no remote RAM/VRAM, TTFT, prefill or decode speed measurements.
