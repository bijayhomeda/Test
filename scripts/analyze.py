"""Flipkart Ads search term analyser.

Reads a Flipkart "Search Term Report" (CSV or Excel), groups it by campaign,
flags search terms that waste money, and sorts them into:

  NEGATIVE  - spending money AND unrelated to the campaign's product
  REVIEW    - spending money but related to the product (never auto-negated;
              consider a bid change instead)
  CHECK     - spending money, relevance unclear: Claude/you decide
  OK        - not wasting money

Usage:
  python scripts/analyze.py reports/<report file> [--out outputs/<name>.xlsx]

The script is a first pass. Claude reviews every CHECK row (and spot-checks
NEGATIVE rows) before anything is added in Flipkart. See CLAUDE.md.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent

# Flipkart's column names vary between report versions, so each field
# accepts several spellings (compared lower-case, without punctuation).
COLUMN_ALIASES = {
    "campaign_id": ["campaign id", "campaignid"],
    "campaign_name": ["campaign name", "campaign", "campaignname"],
    "ad_group": ["adgroup name", "ad group name", "ad group", "adgroup"],
    "search_term": ["search term", "query", "search query", "keyword query", "customer search term", "search terms"],
    "keyword": ["keyword", "targeted keyword", "keyword text"],
    "views": ["views", "impressions"],
    "clicks": ["clicks"],
    "spend": ["sumcost", "ad spend", "spend", "cost", "spends", "total spend"],
    "orders": ["direct units sold", "total converted units", "units sold", "orders", "conversions",
               "total units", "converted units"],
    "indirect_orders": ["indirect units sold", "indirect converted units"],
    "revenue": ["total revenue", "revenue", "sales", "direct revenue", "gmv", "total gmv"],
    "indirect_revenue": ["indirect revenue"],
}
REQUIRED = ["campaign_name", "search_term", "spend"]


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower().replace("_", " ")).strip()


def load_report(path: Path) -> pd.DataFrame:
    if path.suffix.lower() in (".xlsx", ".xls"):
        raw = pd.read_excel(path, header=None)
    else:
        import csv
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
            rows = list(csv.reader(f))
        width = max(len(r) for r in rows)
        raw = pd.DataFrame([r + [""] * (width - len(r)) for r in rows])
    # Flipkart reports can have title rows above the header: find the header row.
    header_row = 0
    for i in range(min(20, len(raw))):
        cells = {norm(c) for c in raw.iloc[i].tolist()}
        if any(a in cells for a in COLUMN_ALIASES["search_term"]):
            header_row = i
            break
    df = raw.iloc[header_row + 1:].copy()
    df.columns = [str(c) for c in raw.iloc[header_row].tolist()]
    df = df.dropna(how="all")

    mapping = {}
    normalized = {norm(c): c for c in df.columns}
    for field, aliases in COLUMN_ALIASES.items():
        for a in aliases:
            if a in normalized and normalized[a] not in mapping.values():
                mapping[field] = normalized[a]
                break
    missing = [f for f in REQUIRED if f not in mapping]
    if missing:
        sys.exit(f"Could not find columns for {missing}.\nColumns in the file: {list(df.columns)}\n"
                 "Add the right name to COLUMN_ALIASES in scripts/analyze.py.")

    out = pd.DataFrame({f: df[c] for f, c in mapping.items()})
    for f in ["views", "clicks", "spend", "orders", "indirect_orders", "revenue", "indirect_revenue"]:
        if f in out:
            out[f] = pd.to_numeric(out[f].astype(str).str.replace(r"[^0-9.\-]", "", regex=True),
                                   errors="coerce").fillna(0)
        else:
            out[f] = 0.0
    out["orders"] = out["orders"] + out["indirect_orders"]
    out["revenue"] = out["revenue"] + out["indirect_revenue"]
    out["search_term"] = (out["search_term"].astype(str)
                          .str.replace(r"[\x00-\x1f\x7f]", " ", regex=True)
                          .str.replace(r"\s+", " ", regex=True).str.strip().str.lower())
    out["campaign_name"] = out["campaign_name"].astype(str).str.strip()
    if "campaign_id" not in out:
        out["campaign_id"] = ""
    return out


def load_config():
    settings = yaml.safe_load((ROOT / "config/settings.yaml").read_text())
    camps = yaml.safe_load((ROOT / "config/campaigns.yaml").read_text()) or {}
    globals_ = [l.strip().lower() for l in (ROOT / "config/global_negatives.txt").read_text().splitlines()
                if l.strip() and not l.startswith("#")]
    return settings, camps.get("campaigns") or [], globals_


def find_campaign_cfg(name: str, cid: str, camps: list[dict]) -> dict | None:
    for c in camps:
        if cid and str(c.get("campaign_id", "")).strip() == str(cid).strip():
            return c
        if norm(c.get("campaign_name", "")) == norm(name):
            return c
    return None


def contains(term: str, phrase: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase.lower()) + r"(?![a-z0-9])", term) is not None


def classify(row, cfg, globals_, rules) -> tuple[str, str]:
    spend, clicks, orders = row["spend"], row["clicks"], row["orders"]
    roi = row["revenue"] / spend if spend else None
    waste = []
    if orders == 0 and spend >= rules["min_spend_no_orders"]:
        waste.append(f"Rs.{spend:.0f} spent, 0 orders")
    if orders == 0 and clicks >= rules["min_clicks_no_orders"]:
        waste.append(f"{clicks:.0f} clicks, 0 orders")
    if roi is not None and spend >= rules["min_spend_for_roi"] and roi < rules["max_roi"]:
        waste.append(f"ROI {roi:.2f}")
    if not waste:
        return "OK", ""
    why = "; ".join(dict.fromkeys(waste))
    term = row["search_term"]
    protected = [p for p in (cfg or {}).get("protected_terms", []) if contains(term, p)]
    neg_hits = [n for n in (cfg or {}).get("negative_hints", []) if contains(term, n)]
    glob_hits = [g for g in globals_ if contains(term, g)]
    if neg_hits or glob_hits:
        # An unrelated word wins even if a product word is also present
        # ("rosemary hair colour" is still a hair-colour search).
        return "NEGATIVE", f"{why}. Unrelated word: {', '.join(neg_hits + glob_hits)}"
    if protected:
        return "REVIEW", f"{why}. Related to product ({', '.join(protected)}): keep, review bid"
    return "CHECK", f"{why}. Relevance unclear"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("report", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    settings, camps, globals_ = load_config()
    rules = settings["waste_rules"]
    df = load_report(args.report)
    # Flipkart lists every search that showed an ad; most never got a click
    # and cost nothing. Only search terms that spent money matter here.
    df = df[df["spend"] > 0]

    agg = (df.groupby(["campaign_id", "campaign_name", "search_term"], dropna=False)
             [["views", "clicks", "spend", "orders", "revenue"]].sum().reset_index())
    agg["roi"] = (agg["revenue"] / agg["spend"]).where(agg["spend"] > 0).round(2)

    results = []
    for _, r in agg.iterrows():
        cfg = find_campaign_cfg(r["campaign_name"], r["campaign_id"], camps)
        status, reason = classify(r, cfg, globals_, rules)
        results.append((status, reason, cfg["product"] if cfg else "(not in campaigns.yaml)"))
    agg[["status", "reason", "product"]] = pd.DataFrame(results, index=agg.index)
    agg = agg.sort_values(["campaign_name", "status", "spend"], ascending=[True, True, False])

    summary = (agg.groupby(["campaign_id", "campaign_name", "product"], dropna=False)
                  .apply(lambda g: pd.Series({
                      "total_spend": g["spend"].sum(),
                      "search_terms": len(g),
                      "negative": (g["status"] == "NEGATIVE").sum(),
                      "negative_spend": g.loc[g["status"] == "NEGATIVE", "spend"].sum(),
                      "check": (g["status"] == "CHECK").sum(),
                      "check_spend": g.loc[g["status"] == "CHECK", "spend"].sum(),
                      "review": (g["status"] == "REVIEW").sum(),
                  }), include_groups=False).reset_index())

    cols = ["campaign_id", "campaign_name", "product", "search_term", "status", "reason",
            "spend", "clicks", "views", "orders", "revenue", "roi"]
    out = args.out or ROOT / "outputs" / f"negatives_{date.today().isoformat()}.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Summary", index=False)
        agg[agg.status == "NEGATIVE"][cols].assign(approve="YES").to_excel(xw, sheet_name="Negative candidates", index=False)
        agg[agg.status == "CHECK"][cols].assign(decision="").to_excel(xw, sheet_name="Check relevance", index=False)
        agg[agg.status == "REVIEW"][cols].to_excel(xw, sheet_name="Related - review bid", index=False)
        agg[cols].to_excel(xw, sheet_name="All search terms", index=False)
        for ws in xw.book.worksheets:
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in col[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)
            ws.freeze_panes = "A2"

    unknown = sorted(set(agg.loc[agg["product"] == "(not in campaigns.yaml)", "campaign_name"]))
    print(f"Rows with spend: {len(df)} | campaigns: {agg.campaign_name.nunique()} | search terms: {len(agg)}")
    print(summary.to_string(index=False))
    if unknown:
        print("\nCampaigns missing from config/campaigns.yaml (relevance judged by Claude):")
        for u in unknown:
            print("  -", u)
    print(f"\nSaved: {out}")


if __name__ == "__main__":
    main()
