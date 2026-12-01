# V46 — Claude controlled policy analysis (exploratory)

Research decisions and authorizations belong to the researcher. AI systems are implementation/evaluation tools and experimental model configurations. No independent human semantic review was performed.

## Findings
- 54 assignments, 18 paired tasks × three policies, 43 behaviorally graded, 32 resolved.
- Native-like and Soft: 12/18 each, identical binary outcomes across all 18 tasks. Hard: 8/18; one win, five losses and twelve ties versus each comparator (exact two-sided McNemar p=0.21875, unadjusted).
- Common read scope: 142 file incidences per policy; write scope: 142, 142, 33. Hard reduces permitted write incidences by 76.76%, not input tokens. Full reference-file write coverage: 32/37 resolved; partial 0/8; zero 0/9. These are assignment incidences, not independent samples.
- Four of five Hard losses have incomplete reference write coverage; the remaining loss has full coverage and EDIT_APPLY_FAILED. No causal inference. Ten outside-write NEED_FILE incidences hit reference files outside the scope; seven are outside common read. No observed scope denials. Diagnostic recovery trigger: 13/54 assignments; no recovery run.
- Costs reported by provider: USD 2.428870, 2.413644, 2.424532 respectively; total USD 7.267046. Billing incomplete. Historical shared selection acquisition cost is separately documented, not incurred again in V44.1/V45. Common read construction is shared, not attributable exactly to individual policies.
- No new model calls, Docker runs, or provider changes in V46. Qwen's 54 sealed requests remain unsent; no adaptation based on Claude results.
- No claim of superiority, equivalence, noninferiority, or full native-agent comparison. RQ3 requires a separately frozen decision rule and disjoint evaluation cohort.

## Reproduce
Use Python 3 standard library only:
```
python -S analyze46.py --v45 <V45_SAFE.zip> --v441 <V441_SAFE.zip> --v43 <V43_SAFE.zip> --v42 <V42_analysis.zip> --out <local_output>
```
The four source archives are SHA-256 pinned in the implementation and ANALYSIS.json. The script rechecks the V44.1 ledger hash, request and response receipt joins, matched factorial cohort, telemetry and aggregate counts. It creates ANALYSIS.json and ATTEMPTS_LOCAL.csv. The latter is local-only under V45's publication boundary. Original source receipts and evaluator artifacts remain local. No raw response/patch/log regrade is implied. Missing measurements remain null; unexecuted stages are not imputed. Pipeline time is observed API plus executed evaluation stages, not full end-to-end time. P2P results are repeated test incidences on shared tasks, not independent tests.

## Validation
Two deterministic runs produced identical analysis and local CSV hashes; altered V45 ZIP rejected before analysis. Source JSON report-level validation only, no fresh behavioral evaluation.
