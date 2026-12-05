# V58 closeout — 2026-12-05 (Cairo)

Status `V58_FROZEN_SCOPES_COMPLETE_REPAIR_PREFLIGHT_PENDING`. Source safe ZIP SHA-256 `969a9a7412eaf810da7c1fa6f00301c19bfd28833a395e35d968c954cf14ee76`; sole REPORT.json SHA-256 `de7397f564b3d2567abfd83b2bec0da144e4e28f59f244c0b7d7f5535a9f0a5b` (ZIP CRC pass). Private scoring seal `bfcb6abf06eaf766c7b0735a4509f187357460ac5e4b3ff1338683ea8d6a8925`. Owner transcript reports 13/13 tests, 19/19 scoring, 19/19 raw receipts reverified, remote publication commit `26403c437aa04a1d026917749ead23b9cb3f070a`. Report-level recomputation here; private raw scope/score joins are deferred to V59 on the owner's workspace. No new model calls, no new repair/embedding/SIP calls, Docker pulls or behavioral tests reported.

| Metric | Value |
|---|---:|
| SIP file incidences | 25 |
| BM25-K5 / Dense-K5 file incidences | 95 / 95 |
| Scored classifier candidates | 641 |
| KEEP / ADD / DROP / NOT_SELECTED | 23 / 14 / 2 / 602 |
| RM-CSS S / common R file incidences | 37 / 156 |
| RM-CSS S / common R source bytes | 1,251,371 / 5,000,425 |
| S scope size histogram (1,2,3,4) | 7,8,2,2 |
| Hard-compact / Soft routing | 5 / 14 |
| Adaptive read / write file incidences | 132 / 132 |
| Adaptive source bytes | 4,279,075 |
| Python stage wall (s) | 6.8405642 |
| CPU (s) | 2.875 |
| Peak client RSS (bytes) | 142819328 |
| Outer PowerShell wall (s) | 15.6826313 |
| New API cost | 0 |

S vs R: 76.2821% fewer file incidences and 74.9747% fewer source bytes. Adaptive vs R: 15.3846% fewer file incidences and 14.4258% fewer source bytes. These are structural exposure measurements, not measured input token, latency, invoice savings or correctness. RM-CSS retained 23/25 SIP choices, dropped 2, added 14. The classifier candidate count differs from the full eligible universe and the repair pool. 95 independently assigned repair slots per model, no memoized response reuse. V59 prepares one proposed Qwen model block; model and budget require separate approval. V56/V54 reported acquisition costs remain billing pending; no new API cost in V58. No tuning, task replacements, reference coverage evaluation, noninferiority, superiority or confirmatory inference. Existing V56 Python return-in-finally warning remains historical; no modification to V56. No need to replay any paid request.
