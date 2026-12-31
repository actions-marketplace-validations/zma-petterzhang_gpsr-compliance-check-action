#!/usr/bin/env python3
"""Zero-dependency EU 2023/988 GPSR & Amazon 100632 catalog compliance checker."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

EU_RP_COUNTRIES = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR",
    "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK",
    "SI", "ES", "SE", "XI",
}
CONTACT_RE = re.compile(r"^([^@\s]+@[^@\s]+\.[^@\s]+|https?://\S+)$", re.I)


def evaluate_product(item: dict) -> dict:
    issues: list[dict[str, str]] = []
    sku = str(item.get("model_sku") or item.get("sku") or "UNKNOWN").strip()
    name = str(item.get("product_name") or item.get("title") or "").strip()
    category = str(item.get("category") or "general").strip().lower()
    batch = str(item.get("batch_or_gtin") or item.get("gtin") or item.get("barcode") or "").strip()

    mfg = item.get("manufacturer") if isinstance(item.get("manufacturer"), dict) else {}
    mfg_name = str(mfg.get("name") or item.get("manufacturer_name") or "").strip()
    mfg_addr = str(mfg.get("address") or item.get("manufacturer_address") or "").strip()
    mfg_ct = str(mfg.get("contact") or item.get("manufacturer_contact") or "").strip()

    rp = item.get("eu_rp") if isinstance(item.get("eu_rp"), dict) else {}
    rp_name = str(rp.get("name") or item.get("eu_rp_name") or "").strip()
    rp_addr = str(rp.get("address") or item.get("eu_rp_address") or "").strip()
    rp_cc = str(rp.get("country") or item.get("eu_rp_country") or "").strip().upper()
    rp_ct = str(rp.get("contact") or item.get("eu_rp_contact") or "").strip()

    def add(code: str, severity: str, msg: str) -> None:
        issues.append({"code": code, "severity": severity, "message": msg})

    if not name:
        add("GPSR-NAME", "error", "Missing product name/title.")
    if not batch:
        add("GPSR-TRACEABILITY", "error", "Missing GTIN/EAN/batch traceability code (Art. 9(5)).")
    if not mfg_name or not mfg_addr:
        add("GPSR-MFG", "error", "Incomplete manufacturer name or postal address (Art. 9(6)).")
    if not CONTACT_RE.match(mfg_ct):
        add("GPSR-MFG-CONTACT", "error", "Missing valid manufacturer complaint email or URL (Art. 9(6)).")

    if not rp_name or not rp_addr or not CONTACT_RE.match(rp_ct):
        add("AMZ-100632-RP", "error", "Missing EU Responsible Person name, address, or valid contact (Art. 16).")
    elif rp_cc not in EU_RP_COUNTRIES:
        add("AMZ-100632-COUNTRY", "error", f"EU RP country '{rp_cc}' is not in EU27/Northern Ireland (XI).")

    specs = item.get("specs") if isinstance(item.get("specs"), dict) else {}
    if category in ("toys_kids", "toys") and not str(specs.get("min_age") or item.get("min_age") or "").strip():
        add("GPSR-TOY-AGE", "warning", "Missing minimum age grading for toy/child product.")
    if category == "electronics" and not str(specs.get("voltage_or_battery") or item.get("voltage_or_battery") or "").strip():
        add("GPSR-ELEC-SPEC", "warning", "Missing voltage/battery specification for electronics.")

    errors = sum(1 for i in issues if i["severity"] == "error")
    warnings = sum(1 for i in issues if i["severity"] == "warning")
    score = max(0, 100 - errors * 20 - warnings * 5)
    amz_ready = not any(i["code"].startswith("AMZ-100632") for i in issues) and errors == 0
    return {
        "sku": sku,
        "name": name,
        "score": score,
        "error_count": errors,
        "warning_count": warnings,
        "amazon_100632_ready": amz_ready,
        "issues": issues,
    }


def load_items(path_arg: str) -> list[dict]:
    p = Path(path_arg)
    if not p.exists():
        raise FileNotFoundError(f"Path not found: {p}")
    files = sorted(p.rglob("*")) if p.is_dir() else [p]
    items: list[dict] = []
    for fp in files:
        if not fp.is_file():
            continue
        if fp.suffix.lower() == ".json":
            raw = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                items.extend(x for x in raw if isinstance(x, dict))
            elif isinstance(raw, dict):
                items.append(raw)
        elif fp.suffix.lower() == ".csv":
            with fp.open("r", encoding="utf-8", newline="") as f:
                sample = f.read(1024)
                f.seek(0)
                delim = ";" if sample.count(";") > sample.count(",") else ","
                for row in csv.DictReader(f, delimiter=delim):
                    items.append(dict(row))
    return items


def _write_output(name: str, value: str) -> None:
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def _write_summary(md: str) -> None:
    gh_sum = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh_sum:
        with open(gh_sum, "a", encoding="utf-8") as f:
            f.write(md + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EU 2023/988 GPSR & Amazon 100632 checker")
    parser.add_argument("--path", required=True, help="JSON/CSV file or directory")
    parser.add_argument("--fail-on-error", default="false")
    args = parser.parse_args(argv)

    items = load_items(args.path)
    if not items:
        print("Error: no product records found", file=sys.stderr)
        return 2

    reports = [evaluate_product(it) for it in items]
    avg_score = round(sum(r["score"] for r in reports) / len(reports))
    blocked = sum(1 for r in reports if not r["amazon_100632_ready"])
    passed = blocked == 0

    lines = [
        "## EU GPSR (2023/988) & Amazon 100632 Audit Report",
        "",
        f"- **SKUs Audited**: `{len(reports)}`",
        f"- **Average Score**: `{avg_score}/100`",
        f"- **Blocked (100632 / Errors)**: `{blocked}`",
        "",
        "| SKU | Score | Errors | Amazon 100632 |",
        "| --- | --- | --- | --- |",
    ]
    for r in reports:
        lines.append(
            f"| `{r['sku']}` | {r['score']}/100 | {r['error_count']} | "
            f"{'READY' if r['amazon_100632_ready'] else 'BLOCKED'} |"
        )
    lines.append("")
    for r in reports:
        for i in r["issues"]:
            lines.append(f"- **[{i['code']}]** ({i['severity']}) `{r['sku']}`: {i['message']}")
    lines.append("")
    lines.append("> Free 6-language SVG labels & technical file builder: https://gpsr.minggela.com")
    md = "\n".join(lines)
    print(md)
    _write_summary(md)
    _write_output("score", str(avg_score))
    _write_output("passed", "true" if passed else "false")
    _write_output("blocked_count", str(blocked))

    fail_flag = str(args.fail_on_error).strip().lower() in ("true", "1", "yes")
    return 1 if (fail_flag and not passed) else 0


if __name__ == "__main__":
    raise SystemExit(main())
