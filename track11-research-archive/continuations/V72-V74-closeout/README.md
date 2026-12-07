# V72–V74: auxiliary coverage-estimator development closeout

**Status:** exploratory diagnostic complete; deployment and target-domain calibration NOT approved. The unit is an already-seen historical real-commit case, not a SWE-bench Verified repair task. The target is full coverage of a nonempty observed change-set proxy, not repair success. None of the following is confirmatory or an independent calibration study.

## Evidence and reproducibility

V72 projected 10,734 candidate file rows for 323 cases (174 Django CMS, 149 Saleor) into 122 numerical task-level fields, excluding the stored file label column. V73 compared six models/baselines using six distinct predictors and a fixed ridge penalty (10, summed loss). V74 reconstructed file labels independently from pinned development proxy artifacts and reproduced all 323 original selected scopes and all five thresholds (0.14, 0.17, 0.20, 0.17, 0.21). This is exact selected-set and threshold reproduction, not a claim that every historical metric or model byte was reproduced. Eight source blobs were verified. V74 used 282 local upstream fits and 47 local threshold searches; no new paid model or embedding requests, Docker runs or behavioral evaluations; no RESERVE/MAIN labels opened.

Historical V73 used scopes with upstream training dependencies crossing the second-stage evaluation boundary. Under the reconstructed fold assignment all 1,292 historical meta-training-scope incidences include upstream exposure to the corresponding meta-test labels (83,460 scope/test-task pairs). Repository holdout exposes 323 meta-training-scope incidences (41,480 pairs). These are reconstructed dependencies, not a measure of numerical optimism. V74 re-estimates the upstream scaler, model and file-selection threshold within allowed training subsets. Explicit split checks report zero outer-test labels used in these fits. Frozen feature generation and earlier exposure are not fully cleared; the result remains conditional on those features and already-seen cases.

## Principal descriptive results

| Evaluation | Model | Brier | Log loss | Pooled ROC-AUC | AP |
|---|---|---:|---:|---:|---:|
| V74 nested historical | Gated prior | 0.141997 | 0.439850 | 0.574658 | 0.202922 |
| V74 nested historical | Size + signals | 0.137305 | 0.423612 | 0.691737 | 0.304352 |
| V74 nested repository | Gated prior | 0.128548 | 0.403966 | 0.566213 | 0.179457 |
| V74 nested repository | Size + signals | 0.159850 | 0.465547 | 0.696655 | 0.336863 |

V74 historical scope targets remain 58 positives/323, 47 empty scopes (276 nonempty). The repository-held-out selector changes the scopes: 51 positives/323, 61 empty (262 nonempty). Thus V73 versus V74 repository metrics cannot be treated as a paired comparison of probability estimators on identical outcomes. Compare models within each scheme, where targets agree. No formal significance, uncertainty intervals, or independent calibration are established. Pooled AUC can be influenced by fold-specific intercepts and cross-repository differences; per-fold and per-repository metrics are included separately. AP is prevalence-sensitive. A lower Brier or log loss measures probabilistic accuracy, not pure calibration. Descriptive calibration-in-the-large error is mean predicted probability minus observed frequency.

For nested repository holdout, the combined model has ~24.35% higher Brier than the gated prior. Its mean prediction is 0.440277 vs observed 29/149=0.194631 on Saleor; on Django CMS, 0.119594 vs 22/174=0.126437. In nonempty scopes the gated prior Brier is 0.158477 vs 0.197067 for the combined model. Stronger ranking therefore does not justify using q for routing. No model, calibration parameters, or routing threshold approved for SWE-bench. Preserve V73 and V74 including the negative transfer result; do not retune on these evaluated cohorts to manufacture a positive result.

## Files

- `ESTIMATOR_METRICS.csv`: 180 aggregate metric rows, all four groups and seven outer splits per version, six methods. Fold and group records are overlapping summaries, not independent samples.
- `CALIBRATION_BINS.csv`: 240 descriptive bin rows for all/nonempty groups; mean and observed fraction omitted for bins with fewer than five cases (including empty bins). This is a public-summary convention, not an analysis change.
- `NESTED_SCOPE_METRICS.csv`: two upstream scope aggregates with actual coverage targets and file-level counts.
- `V73_EXPOSURE_RECONSTRUCTION.csv`: seven aggregate exposure records from V74.
- `PUBLIC_SHA256SUMS.txt`: hashes for the public allowlist.

## Source identities

All three SAFE_RESULT ZIPs validated by SHA256 and CRC before deriving the aggregates. The raw receipts and task-level records are not published by this package. Full local reconstruction requires the original private artifacts and historical code.

- V72 SAFE: `0a243b44776dfb2cc974529aa50f36c3d140603ebf0c956605d5533a788d1e9b`
- V73 SAFE: `1c33796385a5cc4895eae72783c35766d93aee7e5d30a37251425e968ab46d23`
- V74 SAFE: `86882831f8de4ea30bc81508e3c26886be3dea660424c986548cf0b0042cfb05`
- Historical source commit: `6a1ba8d7f3b075f8a2e13a7b639b4460d8c54b70`.
- Previous public closeout commit: `8b387c4081c4ede68233d104fccc1863029ad28b`.
- V74 Windows environment: Python 3.12.7, NumPy 1.26.4, scikit-learn 1.5.2, PyArrow 16.1.0. 21/21 tests passed per execution log; PowerShell wall time 254.0794512 s. The V74 report records Python wall time 248.2080043 s; neither is developer end-to-end repair latency.
