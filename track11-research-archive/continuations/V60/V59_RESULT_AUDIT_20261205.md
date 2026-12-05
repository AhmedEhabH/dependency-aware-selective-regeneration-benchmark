# V59 closeout — 2026-12-05 Cairo

Evidence: researcher terminal transcript, successful final run. V59 SAFE_RESULT ZIP reported SHA-256 `347085d6c8f3c6f241dd6f3c2c6770bf6ba175083d2edea4127fc81baf955829`; actual ZIP not supplied in this conversation. V60 checks it locally against the pinned digest and joins its local report/seal. Initial missing-ZIP and copied-shell-marker errors preceded successful execution and did not reach dispatch. Reported publication ce494f426e53929ce62d0d3be7b8ff340576f373. 17/17 tests; outer wall 79.8202889 s. 95/95 candidate requests prepared, 95/95 proxy context pass, zero new model POSTs.

| Policy | Read file incidences | Write file incidences | Proxy repair input tokens | Input proxy USD | Input proxy + max output USD |
|---|---:|---:|---:|---:|---:|
| Native-like | 156 | 156 | 1,031,759 | 0.3095277 | 0.6208237 |
| Soft | 156 | 156 | 1,032,008 | 0.3096024 | 0.6208984 |
| Hard-common | 156 | 37 | 1,030,911 | 0.3092733 | 0.6205693 |
| Hard-compact | 37 | 37 | 265,278 | 0.0795834 | 0.3908794 |
| Adaptive-compact | 132 | 132 | 883,573 | 0.2650719 | 0.5763679 |
| Total | 637 | 518 | 4,243,529 | 1.2730587 | 2.8295387 |

Total historical byte-based planning guard USD 7.8240809; not an invoice ceiling. Max proxy screen prompt 211,630; plus max output 16,384 = 228,014; historical context 262,144; remaining estimated headroom 34,130. Hard-compact proxy input reduction 74.2888%; Adaptive 14.3625%; Hard-common 0.0822% relative to bounded Native-like; Soft increases 0.0241%. These are candidate preparation estimates, not observed model token/cost savings or correctness evidence. Shared selection preparation and historic/reused costs must be accounted separately per frozen protocol. No new paid allowance. V54+V56 reported new acquisition costs remain USD 0.09249794; billing pending.

## Pre-dispatch correction
Historical `generate.py` parses `@@@ NEED_FILE: path | reason`, not bare `NEED_FILE: path`. The V59 system prompt incorrectly requested the latter. This would systematically under-record evidence requests, possibly compromising later coverage and failure diagnosis. V60 uniformly corrects these two instructions and reseals, re-estimates and checks all 95 candidates. No prior artifacts, model routes, scopes, tasks, order, thresholds, output cap or user-message/source context are changed. Original V59 seal is not dispatchable. No claim of a passing real parser integration or endpoint gate until V60 local execution completes. Production behavioral evaluation and paid dispatch remain pending.
