# Model evaluation (understanding) - 2026-12-09

24 cases per model. VM: CPU-only B4as_v2, so latency is much higher than on a GPU.

## afriqueqwen3.5-4b-instruct

| Metric | Result |
|---|---|
| Intent accuracy | 58% |
| Module accuracy | 75% |
| Entity accuracy (given right intent) | 58% |
| Invalid JSON rate | 4% |
| Input language detected correctly | 46% |
| Reply-language correctness (AUTO) | 67% |
| Latency avg / p95 | 15.1s / 15.3s |

Intent accuracy by set: EN 67%, SW 50%, MIXED 67%, SPOKEN 50%

Sample misses:
- `List all customers with outstanding invoices` expected `unpaid_customers`, got `customer_balance`
- `Who owes us money?` expected `unpaid_customers`, got `unknown`
- `Orodhesha wateja wote wenye deni` expected `unpaid_customers`, got `customer_balance`
- `Nani anatudai pesa?` expected `unpaid_customers`, got `unknown`
- `Ankara zipi zimechelewa zaidi ya siku 30?` expected `overdue_invoices`, got `unknown`
- `Nani hajatuma pesa bado?` expected `unpaid_customers`, got `unknown`
- `eeh... nionyeshe... umm... invoices za Twiga` expected `overdue_invoices`, got `customer_balance`
- `eeh nani... nani anatudai pesa` expected `unpaid_customers`, got `unknown`

## qwen3.5:9b

| Metric | Result |
|---|---|
| Intent accuracy | 92% |
| Module accuracy | 100% |
| Entity accuracy (given right intent) | 92% |
| Invalid JSON rate | 0% |
| Input language detected correctly | 71% |
| Reply-language correctness (AUTO) | 92% |
| Latency avg / p95 | 57.6s / 58.3s |

Intent accuracy by set: EN 100%, SW 83%, MIXED 83%, SPOKEN 100%

Sample misses:
- `Nani anatudai pesa?` expected `unpaid_customers`, got `customer_balance`
- `Wanatudai doh ngapi kwa jumla?` expected `unpaid_customers`, got `customer_balance`
