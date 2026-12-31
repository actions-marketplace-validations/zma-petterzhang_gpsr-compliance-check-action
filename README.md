# EU GPSR & Amazon 100632 Compliance Check Action

Zero-dependency GitHub Action to validate product catalog JSON or CSV files against **Regulation (EU) 2023/988 (GPSR)** and **Amazon EU Error 100632** before publishing listings.

## Usage

```yaml
name: GPSR Check
on: [push, pull_request]
jobs:
  gpsr:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: zma-petterzhang/gpsr-compliance-check-action@v1
        with:
          path: samples/catalog.json
          fail-on-error: 'true'
```

## Outputs

- `score` — Average GPSR readiness score (`0–100`)
- `passed` — `true` when zero SKUs are blocked
- `blocked_count` — Number of SKUs failing EU 2023/988 / Amazon 100632 checks

## Web Tool, 6-Language SVG Labels & Multi-SKU Pack

Need printable 6-language warning labels (DE/FR/IT/ES/NL/EN), Art. 9(2) risk matrices, or 50-SKU batch CSV export? Visit **[EuroGPSR Kit](https://gpsr.minggela.com)**.

*Automated technical pre-check only; not legal advice or EU Responsible Person service.*

## License

MIT
