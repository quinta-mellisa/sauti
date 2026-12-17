# Model evaluation (understanding) - 2026-12-11

24 cases per model. VM: CPU-only B4as_v2, so latency is much higher than on a GPU.

## qwen3.5:4b

| Metric | Result |
|---|---|
| Intent accuracy | 92% |
| Module accuracy | 100% |
| Entity accuracy (given right intent) | 92% |
| Invalid JSON rate | 0% |
| Input language detected correctly | 71% |
| Reply-language correctness (AUTO) | 88% |
| Latency avg / p95 | 32.9s / 36.7s |

Intent accuracy by set: EN 83%, SW 100%, MIXED 100%, SPOKEN 83%

Sample misses:
- `List all customers with outstanding invoices` expected `unpaid_customers`, got `overdue_invoices`
- `eeh... nionyeshe... umm... invoices za Twiga` expected `overdue_invoices`, got `unpaid_customers`

## gemma4:e4b

| Metric | Result |
|---|---|
| Intent accuracy | 79% |
| Module accuracy | 100% |
| Entity accuracy (given right intent) | 79% |
| Invalid JSON rate | 0% |
| Input language detected correctly | 71% |
| Reply-language correctness (AUTO) | 96% |
| Latency avg / p95 | 8.6s / 12.8s |

Intent accuracy by set: EN 67%, SW 83%, MIXED 67%, SPOKEN 100%

Sample misses:
- `Which customers have unpaid invoices?` expected `unpaid_customers`, got `overdue_invoices`
- `List all customers with outstanding invoices` expected `unpaid_customers`, got `overdue_invoices`
- `Ni wateja gani wana ankara ambazo hazijalipwa?` expected `unpaid_customers`, got `overdue_invoices`
- `Wateja wangapi wana unpaid invoices?` expected `unpaid_customers`, got `overdue_invoices`
- `Wanatudai doh ngapi kwa jumla?` expected `unpaid_customers`, got `receivables_report`
