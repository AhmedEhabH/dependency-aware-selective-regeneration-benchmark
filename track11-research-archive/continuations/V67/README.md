# Track 1.1 — V67 multi-objective exploratory evaluation

Date: 2026-12-06. MSc: Selective Regeneration for Token-Efficient Software Evolution. This is a result-analysis extension only; no change to the frozen V52 experimental protocol, V66 results, registered research questions, or post-registration backlog. No new model calls, Docker runs, image pulls or paid replay. Research decisions belong to the researcher.

## Evidence and results

Six pinned safe reports (V56, V58, V63, V64, V65, V66) are joined by ordinal and arm where applicable. All 95 matched assignments on 19 qualified Django tasks are included. 43 resolved, 52 known failures, zero unknown. 69 graded candidates; 26 non-resolved after grading and 26 no-valid-patch/application failures. Historical 401 rejected request is retained separately with a USD 0.16126010 billing reserve, not an additional repair assignment. No invoice reconciliation. No new raw private receipts are inspected in V67; V64/V65 local custody evidence remains the basis. V49 screening gaps remain; no independent human semantic review. Results are exploratory only.

| Arm | Resolved/19 | Repair tokens | Reported cost USD | Response seconds | Response + evaluator/grade seconds |
|---|---:|---:|---:|---:|---:|
| Native-like | 9 | 1,041,564 | 0.37331757 | 401.610 | 660.786 |
| Soft | 8 | 1,059,539 | 0.38185996 | 825.646 | 1083.766 |
| Hard-common | 9 | 1,044,262 | 0.37667817 | 479.071 | 807.155 |
| Hard-compact | 8 | 273,673 | 0.08081758 | 333.782 | 658.226 |
| Adaptive-compact | 9 | 895,031 | 0.29792173 | 332.914 | 683.441 |

Native-like is bounded R, not unrestricted Native. Soft and Hard-common have common read R; Hard-compact changes reads and writes; Adaptive-compact is a frozen scope-ratio heuristic, not calibrated coverage-aware routing. Six comparisons among Native-like, Soft, Hard-common, Adaptive-compact are included, as are four additional contrasts involving Hard-compact. The core-four analysis is historical, not the registered prospective comparison. No best-fixed policy is selected for a confirmatory test from these evaluation results.

## Correctness, overhead, and uncertainty

Native-like and Adaptive-compact share 8 successes, have one exclusive success each, and share 9 failures. Oracle union among the three common-read fixed policies is 11/19 versus the best observed fixed 9/19, a retrospective upper opportunity rather than achievable router accuracy. Hard-compact has one observed P2P regression case among evaluated patches. The 5 pp loss margin is a planning example; equality in observed success does not demonstrate non-inferiority. Approximate paired sample size for 10.53% discordance, true zero difference and one-sided alpha .025: 331 tasks at 80% power, 443 at 90%. Uncertain pilot discordance, repository clustering, multiple comparisons and future policy differences require a prospective power analysis before any confirmatory claim.

Boundaries: (1) repair response only, (2) measured response + independent behavioral evaluation and grading (not full developer-facing E2E), (3) partial hypothetical standalone policy accounting, adding measured shared SIP tokens, cost, response time and scoring task time once per task for each policy. The latter is not an actual repeated acquisition; it excludes incomplete task-level embedding/history/lexical/preparation/validation timing. Shared costs incurred once in actual experiment: SIP 252,418 tokens, USD 0.07963490, response time 291.569 s; V58 per-task scoring sum 3.920 s; separate stage wall times retained. Native-like in this pilot depended on R built from four selectors, so not a zero-selection baseline. Recovery is not executed under frozen protocol. V63 cooldown is separately recorded, not attributed as developer latency. Independent evaluation costs no new API dollars but consumes local CPU/time/RAM. Cache and reasoning counters are subsets, not added to total. Missing provider telemetry and complete developer E2E are NOT_MEASURED; no fabricated values. Per-resolved totals include resources of unsuccessful attempts, not just successful ones. Empty per-attempt grade fields indicate no evaluator run, not zero test passes.

Paired bootstrap (20,000 resamples, fixed seed) gives descriptive percentile intervals; small-sample limitations. Exact McNemar for correctness, exact paired sign tests for resource directions; Holm within each metric across 10 contrasts and separately core six. Not a cross-metric confirmatory testing family. The frozen four adaptive comparisons remain in V66. Point-estimate Pareto frontiers do not establish population dominance. Four-objective repair-only frontier: Hard-compact and Adaptive-compact. Adding independent evaluation puts Native-like back on the frontier. Hypothetical weighted sensitivity uses within-cohort min-max normalization, 0.7 priority + 0.1 for each other objective, or equal 0.25; no human preferences or satisfaction measured. Correctness constraints at 0/5/10 pp are exploratory sensitivity, not a protocol change. Formal NI is not established at any margin in this analysis.

## Files and reproduction

- `ANALYSIS.json`: all numeric results, stage ledger, coverage, exact method and gaps.
- `POLICY_SUMMARY.csv`, `BOUNDARY_EFFICIENCY.csv`: absolute values, relative savings, per-resolved outcomes.
- `PAIRED_COMPARISONS.csv`: 80 metric-specific rows (10 policy pairs × 8 metrics), paired direction, effect, bootstrap CI, p and Holm.
- `OBJECTIVE_TRADEOFFS.csv`: 162 rows (six metric pairs × three boundaries × historical four/five-arm views).
- `PARETO_FRONTIERS.csv`: 42 pairwise/multidimensional frontiers.
- `CORRECTNESS_CONSTRAINTS.csv`, `PREFERENCE_SENSITIVITY.csv`, `SAMPLE_SIZE.csv`: sensitivity and planning.
- `analyze67.py`: standard-library-only analysis; `test67.py`: regression tests.

To reproduce locally: `python -B analyze67.py --source <directory-of-six-original-safe-ZIPs> --public <new-public-output-directory> --private <private-output-directory>`. Source hashes are fixed in the code. Do not publish private output, source ZIPs, raw response IDs, prompts, patches, reference paths, hidden tests, local paths or task-ID mappings. The delivery package includes the six source ZIPs and a private task-level metrics table solely for local research custody. Public tables alone cannot reproduce paired inference without the private source reports. Do not re-run acquisition to reproduce analysis.

## Literature and scope

Published methodological references (venue/publisher records verified 2026-12-06):
- Kapoor et al., *AI Agents That Matter*, TMLR 2025: https://mlanthology.org/tmlr/2025/kapoor2025tmlr-ai/ (joint cost/accuracy, holdouts and reproducibility).
- Xiang et al., *LLM-as-Scheduler: Agentic Workflow Dynamic Scheduling*, ACL 2026: https://aclanthology.org/2026.acl-long.581/
- Xu et al., *MavenCoder: Competitive Code Generation via Model Adaptive Planning Strategies and Multi-Perspective Verification Enhancement*, ACL 2026: https://aclanthology.org/2026.acl-long.1403/
- Su et al., *Beyond Accuracy: Unveiling Inefficiency Patterns in Tool-Integrated Reasoning*, ACL 2026: https://aclanthology.org/2026.acl-long.339/
- *Empirical benchmarking of large language models for data science coding: a multidimensional evaluation*, Empirical Software Engineering 31, 186 (2026): https://doi.org/10.1007/s10664-026-10927-y (publisher https://link.springer.com/article/10.1007/s10664-026-10927-y).
- Matched binary non-inferiority planning background: https://pmc.ncbi.nlm.nih.gov/articles/PMC3176506/ ; the simple sensitivity formula here is a normal approximation, not a reproduction of all clustered methods in that paper.

These references support methodological context, not proof of this study's results or selection of new baselines. No claims of novelty or empirical developer preferences. Next: development-data inventory and leak-free local calibration of q, then prospectively matched common-read policy experiment, then calibrated router and held-out confirmation. Recovery/dynamic expansion remain deferred. If selection, policy and recovery are changed together, their individual contributions cannot be identified.
