# Independent daily BTC valuation references

Three complementary indicators for the latest fully closed UTC BTC/USD session. These are features recorded at calculation time, not target prices, confidence intervals, buy/sell signals or backtested predictions. The four original models and their snapshots are unchanged.

- **Realized Price / MVRV:** inferred circulating supply is Explore21 market capitalization divided by the matching Bitstamp BTC/USD close; realized price is realized capitalization divided by that supply. MVRV is market cap divided by realized cap. This approximates the cost basis of coins by their last on-chain movement, not individual purchase prices; transfers can occur without a trade and Explore21's early-price coverage limits apply.
- **SMA200 / Mayer Multiple:** arithmetic mean of exactly 200 consecutive calendar-day closes, including the snapshot day. The Mayer Multiple is the close divided by that average. No interpolation for missing days.
- **Mining Difficulty Regression:** independent adaptation inspired by [Glassnode research](https://research.glassnode.com/investigating-the-production-cost-of-bitcoin/). Fit ordinary least squares of log daily market capitalization on log raw protocol difficulty using only dates strictly before the snapshot day. Divide the resulting estimated capitalization by contemporaneously inferred supply; compare the BTC/USD close with that reference. Difficulty is dimensionless. Use each epoch from the day after its dated start because the CSV does not establish intraday availability. Carry it forward at most 42 days, never backward; reject missing epochs in the used sequence or insufficient history. This does not reproduce Glassnode's proprietary chart or measure an all-in production cost. Both series trend, so fit is not evidence of causality or predictive power.

Inputs: [Explore21 data and attribution](https://charts.explore21.com/data), [BTC/USD price](https://charts.explore21.com/bitcoin-price), [realized/market capitalization](https://charts.explore21.com/bitcoin-realized-cap) and [mining difficulty](https://charts.explore21.com/bitcoin-mining-difficulty). Source links, CC BY 4.0 attribution, hashes and acquisition upper bound are retained in each output; no raw vendor CSV is published here. Historical observations in the latest source vintage are not evidence of their historical publication dates.

Run:
```sh
(cd models && python -m unittest -v test_valuation)
python models/valuation.py --input-dir /path/to/three/csvs --out models/valuation_snapshots
```

The daily run at 08:00 Europe/Rome (including weekends) checks the previous fully closed UTC session. A same-day retry never overwrites a file; missing inputs are not substituted with yesterday's values. To assess 1/7/30-day returns later, use timestamped live vintages or independently verified historical availability and compare out-of-sample results with the unchanged-price baseline.
