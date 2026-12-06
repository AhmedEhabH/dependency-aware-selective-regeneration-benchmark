# Track 1.1 — V68–V71.2 exploratory coverage-development closeout

Source continuity: V67 published at `6a1ba8d7f3b075f8a2e13a7b639b4460d8c54b70`. This continuation reports historical development recovery and a negative result, not a new confirmatory evaluation. The approved RQs and frozen policy protocols are unchanged. No paid model or embedding calls and no new behavioral tests were made in V68–V71.2. V70 alone performed an explicitly authorized local DEV10 baseline fit.

| Stage | Outcome |
|---|---|
| V68 | Bounded inventory: 34,137 files visited, 25,000 candidate artifacts, 1,057 schema inspections, 1,021 unique inspected hashes, 10 shortlisted artifacts, no admitted training tasks. Content-read limit reached. Counts of artifacts are not independent tasks. |
| V69.1 | Recovered 10 historical development and 18 seen exploratory SWE tasks, all 28 feature-label joins. Harmonized all-reference and eligible-reference labels, retained historical non-test boundaries. No exact task or parent overlap with the recent 19 or between cohorts. No automatic admission. |
| V70 | Verified the 28 joins, screened 47 issues in 1,081 pairwise comparisons; no flags at trigram Jaccard 0.8; maximum 0.07118644. This is not proof of contamination clearance. Legacy classifier exposure remains unverified. Authorized DEV10-only exploratory leave-one-out baseline; no independent calibration. |
| V71 | Stopped at classifier representation integrity check; no labels recovered. |
| V71.1 | Verified identical classifier content in Git LF and historical Windows CRLF representations. Recovered 293 auxiliary cases. 30 older cases held due to record linkage. |
| V71.2 | Verified and reused the 293 rows; recovered 30 additional rows after reconciling exact 12-character commit prefixes with full pinned manifest identities. 323/323 feature-label joins, no remaining holds, no auxiliary training admission. |

## SWE reference labels vs historical real-commit proxy

Keep SWE cohorts separate: DEV10 (5/10 RM-CSS full-reference coverage), seen historical 18 (9/18), and seen recent 19 (15/19). Do not relabel the seen cohorts as independent held-out data. `COVERAGE_AGGREGATES.csv` reports each selector and its reference boundary separately; empty eligible-reference cases are not positives or negatives. Reference coverage is not behavioral correctness.

The legacy OOF auxiliary cohort has 323 cases, from Django CMS V1 (30), Django CMS V2 (144), and Saleor (149). These are development-member historical real-commit change-set proxies, **not additional SWE-bench Verified tasks**, not the same repository population as SWE-bench, and not final deployed selector scopes. The OOF scope file covers the exact roster of the legacy classifier, including 47 empty predictions; the original file classifier had 10,734 candidate rows, 11 numerical features, and five folds. No new held-out labels were opened. All 323 proxy labels are nonempty; 58 full and 265 incomplete; pooled TP=310, FP=505, FN=665, micro recall=31.7949%, precision=38.0368%, F1=34.6369%. These aggregate metrics summarize the three recovered auxiliary cohorts only; they do not combine SWE and real-commit evidence. Two Django CMS cohorts are one repository, not two independent repositories.

## Negative baseline result

`DEV10_BASELINE.csv` retains the V70 result. Fixed q=0.5: Brier 0.25; prior: 0.29752066; ridge logistic regression on scope ratio: 0.30891290. Ridge was worse than the simple fixed probability; no router threshold was fitted. Pooled LOO ROC-AUC for the empirical prior is zero due to fold-specific prevalence inversion on this balanced dataset; do not interpret it or the ridge AUC as a validated discrimination result. Calibration slope/intercept not reliably estimable; independent calibration and held-out metrics NOT_MEASURED. No model chosen for deployment.

## Next gates

Audit richer candidate features and upstream OOF training/threshold provenance. Second-stage CV over historical OOF outputs is not automatically independent; the upstream model can have trained on the other meta-level folds. Auxiliary exploratory development needs separate approval, and transfer to SWE-bench needs independent validation. Preserve the fixed policies and separate selection, policy choice, and recovery effects. Keep multi-objective accounting from V67, including failed-attempt resources, and mark unavailable metrics NOT_MEASURED. No inference of non-inferiority or new behavioral success from this closeout.

Public files are aggregate-only and contain no private case records, source receipt bytes, raw prompts/responses, gold paths or local filesystem locations. Original evidence is retained privately. This note does not publish the V72 result, which is pending execution.
