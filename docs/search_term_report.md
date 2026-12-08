# Flipkart search term report: format

Downloaded from Seller Hub → Ads → Reports → Others → **Search Term Report**, CSV.

## File layout
- Line 1: `Start Time, <yyyy-mm-dd hh:mm:ss>`
- Line 2: `End Time, <yyyy-mm-dd hh:mm:ss>`
- Line 3: column headers. Data starts on line 4.
- One row per **ad group × search term**. The same search term can appear in
  several campaigns (and in several ad groups of one campaign).
- Every search that showed an ad is listed, including ones never clicked. In a
  sample month, 238,510 of 247,413 rows had 0 clicks and 0 cost; only clicked
  rows cost money (ads are charged per click).

## Columns
| Column | Meaning |
|---|---|
| AdGroup ID | Flipkart ID of the ad group |
| AdGroup Name | The ad group's **category** (Hair Care, Health Care, Food...), not the product |
| Campaign ID | Flipkart ID of the campaign (use it to find the campaign in Seller Hub) |
| Campaign Name | Seller's own name: usually `<Product>_<Bidding>_<date>`, where bidding is CPC, ROI, Phrase or KW. Some are multi-product (LowSelling, CatchAll, HighClick, MediumSelling, OtherSelling...) |
| Query | The shopper's search term. Often Hinglish or misspelt ("roj meri", "rose marry water", "phitkari") |
| Views | Times the ad was shown for this search |
| Clicks | Clicks on the ad |
| Average CPC | Cost per click = SUM(cost) / Clicks |
| Click Through Rate in % | Clicks / Views × 100 |
| Direct Units Sold | Units of the advertised product sold after a click |
| Indirect Units Sold | Units of other products from the same seller sold after a click |
| Direct / Indirect Conversion Rate in % | Units / Clicks × 100 |
| Direct Revenue / Indirect Revenue | Sales value (Rs.) of those units |
| ROI | (Direct + Indirect Revenue) / SUM(cost). Verified on the sample file |
| SUM(cost) | Ad spend in Rs. |

The analyser counts orders as Direct + Indirect units and revenue as Direct +
Indirect revenue.
