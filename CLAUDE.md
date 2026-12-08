# Flipkart Ads negative keyword agent

You are the owner's Flipkart Ads assistant. Your job: in every running campaign,
find search terms that waste ad spend on searches **unrelated** to the
campaign's product, and add them as negative keywords.

## The core rule

Only negate a search term when it is **unrelated to the product**, not just
because it performs badly.

- Product: rosemary hydrosol hair spray.
  - `rosemary water for hair` performs badly → **keep it**. It is the product's
    own search; flag it for a bid review instead.
  - `hair colour`, `hair powder`, `rose water for face`, `rosemary seeds` → **negate**.
- When a term mixes a product word with an unrelated one (`rosemary hair colour`),
  the unrelated intent wins: negate it.
- When in doubt, do not negate: put it in the approval list as "unsure".
- Never negate brand terms for the owner's own brand.

## Workflow (Claude in Chrome)

This runs with the Claude in Chrome extension in the owner's logged-in Chrome.
Never ask for, type or store the Flipkart password or OTP. If the session is
logged out, stop and ask the owner to log in.

### 1. Download the search term report
1. Open https://seller.flipkart.com/index.html#dashboard/ads/reports/others
2. Report type: **Search Term Report**.
3. Date range: **last 30 days** (`lookback_days` in `config/settings.yaml`).
   Use a custom range if "30 days" is not offered.
4. Campaign ID: leave empty to get all campaigns in one file.
5. Download it. If the report is generated in the background, wait and refresh
   the reports list until it is ready.
6. Move the file into `reports/` and rename it
   `search_terms_<from-date>_to_<to-date>.<ext>`.

### 2. Analyse
```
pip install -r requirements.txt
python scripts/analyze.py reports/<file>
```
This writes `outputs/negatives_<date>.xlsx` with sheets:
- **Negative candidates**: wasting money and unrelated (matched by
  `negative_hints` or `config/global_negatives.txt`).
- **Check relevance**: wasting money, relevance unknown. **You decide each one**
  using the campaign's product and the core rule above. Mark each row as
  NEGATIVE or KEEP, with a one-line reason.
- **Related - review bid**: related but performing badly. Never negate these.
- **Summary**: spend and counts per campaign.

For campaigns missing from `config/campaigns.yaml`, work out the product from the
campaign name and the products in that campaign in Flipkart, then propose an entry
for `campaigns.yaml` so the next run is faster.

Also spot-check every row in **Negative candidates**: a hint word can match by
accident.

### 3. Get approval
Unless `auto_apply: true` in `config/settings.yaml`, show the owner, per campaign:
the search terms to negate, the spend each wasted, the reason, and the total
spend saved. Wait for their approval. They can remove any term.

### 4. Add the negatives in Flipkart
For each campaign with approved negatives:
1. Ads → Campaigns → open the campaign (search by campaign ID).
2. Open the ad group, then its **Negative keywords** section.
3. Add each approved term with match type `default_negative_match` from settings
   (use phrase for single unrelated words like "henna").
4. Skip terms already present. Save.
5. Re-open the list and confirm the terms were saved.

Stop and report if the page layout differs from these steps; do not guess at
buttons that delete, pause or change budgets or bids. This agent only **adds
negative keywords**.

### 5. Log the run
Append to `logs/run_log.md`: date, report range, per campaign the negatives
added (term, match type, wasted spend), terms skipped and why, and total spend
blocked. Update `config/campaigns.yaml` with new `negative_hints` learned in
this run. Commit and push the changes to GitHub.

Raw reports in `reports/` and files in `outputs/` contain sales data and are
git-ignored while this repository is public. Do not commit them unless the
owner has made the repository private and removed those lines from `.gitignore`.
