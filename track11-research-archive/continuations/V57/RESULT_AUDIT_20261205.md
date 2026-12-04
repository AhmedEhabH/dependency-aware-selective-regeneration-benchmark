# V56 execution evidence — 2026-12-05 (Cairo)

Status: V56_SIP_COMPLETE_EXPLORATORY_BILLING_PENDING. Uploaded safe ZIP SHA-256: `0c2a78a992682758ba0df4aaf3f57bfe0a4a56f2d3b3906ba665bed001e81418`. Sole REPORT.json SHA-256: `53ede9b3cfac2cd675fa3fbb48d8442703ebe2753da04e1e905b3c3b9e0fdb96`. ZIP CRC passed. Report-level recomputation only; private raw bytes not yet independently revalidated. Preparation publication commit: `6907572b8477e8ffcd01f530804d27be3b9553a2`. Runtime transcript reports 11/11 local tests passing; mock POSTs excluded from live counts.

| Metric | Result |
|---|---:|
| Assigned / POSTs / accepted / unsent | 19 / 19 / 19 / 0 |
| Distinct response IDs | 19 |
| HTTP 200 / reported qwen/qwen3-coder / DeepInfra / stop | 19/19 |
| Input / output / total tokens | 246833 / 5585 / 252418 |
| Reported cached input / cache writes / reasoning | 0 / 0 / 0 |
| Provider-reported USD | 0.0796349 |
| Unresolved attempt guard USD | 0 |
| Historical planning guard / authorized allowance USD | 0.5305978 / 0.60 |
| Unused V56 planning allowance USD | 0.5203651 |
| SIP file incidences | 25 (16 one-file, 1 two-file, 1 three-file, 1 four-file) |
| API latency sum / mean / median / sample SD / max (s) | 291.569254 / 15.345750 / 9.621071 / 15.966286 / 68.050285 |
| Cooldown / Python stage / outer PowerShell wall (s) | 90.005603 / 388.098906 / 408.689832 |
| Client CPU (s) / peak RSS (bytes) | 2.109375 / 113631232 |

Costs recomputed from reported usage at historical rates. No retries, fallback, embedding, repair, behavioral runs or image pulls reported. Billing pending; 84.99% below the planning guard is not a controlled cost-saving effect. New V54+V56 reported costs USD 0.09249794 (146 paid calls); reused acquisition, local resources and prior allowances separate. True provider TTFT, prefill, decode speed and RAM/VRAM unavailable. No zero imputation.

## Decisions and open items

Retain V52 frozen five-arm design. No correctness, recall, superiority, noninferiority or confirmatory claim. No new authorization to repair or replay SIP. Next: independently verify local original locks, raw bytes, usage, selected paths, sealed requests and original validator in V57. Score with the original pinned implementation only after integration review. Preserve historical V56 code despite Python's `return in finally` SyntaxWarning; no paid rerun. Public record excludes task identities, prompts, selected paths, response IDs, private directories and raw payloads. No independent human semantic review established.
