# Flipkart Ads negative keyword agent

An agent that reviews the last 30 days of search terms in every Flipkart Ads
campaign and adds unrelated, money-wasting search terms as negative keywords.
Search terms related to the product are never negated, even if they perform
badly; they are flagged for a bid review instead.

The full playbook Claude follows is in [CLAUDE.md](CLAUDE.md).

## How to run it

1. Open Chrome with the **Claude in Chrome** extension, logged into Flipkart Seller Hub.
2. Open Claude with this repository and say: **"Run the Flipkart negative keyword agent."**
3. Claude downloads the search term report, analyses it, and shows you the
   negatives it wants to add for each campaign.
4. You approve, and Claude adds them in Flipkart and logs the run here.

You can also run only the analysis: put a downloaded report in `reports/` and run
```
python scripts/analyze.py reports/<file>
```

## Files

| Path | What it is |
|---|---|
| `CLAUDE.md` | The agent's step-by-step instructions |
| `config/settings.yaml` | When a term counts as wasting money (spend, clicks, ROI), and the approval setting |
| `config/campaigns.yaml` | Each campaign's product, words that make a term related, and unrelated words |
| `config/global_negatives.txt` | Words unrelated to every product |
| `scripts/analyze.py` | Splits the report by campaign and sorts every search term |
| `samples/` | A made-up report for testing |
| `reports/`, `outputs/` | Your downloaded reports and results (not uploaded to GitHub while the repository is public) |
| `logs/run_log.md` | What was added in each run |
