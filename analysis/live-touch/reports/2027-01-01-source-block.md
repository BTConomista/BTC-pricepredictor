# Daily touch forecast attempt — 2027-01-01 UTC

Status: **blocked at 02:39 UTC; no forecast emitted for the 2027-01-02 window**. This is not a permanent missed-window classification while the prospective window has not yet started.

The previously authorized, bounded 45-day BTC/USD endpoint (`2026-11-17` through `2026-12-31`) returned HTTP 402 with `key_required` at 02:39:04 UTC. Explore21 now requires its free Developer Key for historical data, effective 2027-01-01 ([official key documentation](https://charts.explore21.com/data/key)). A keyless latest/snapshot response is not a replacement for the required complete bounded OHLC series and frozen training export. No configured key or approved persistent secret store was available; no payment, key generation, alternate chart download to avoid the requirement, or stale-data substitution was attempted.

Reconciled the seven immutable forecasts and receipts and eight existing outcomes against the verified repository tree. Ten windows have matured; eight have verified outcomes, two remain missing (not negative price outcomes), and 39 are still pending. No invalid records found. The coverage snapshot is append-only. The model, specification, original forecasts and outcomes are unchanged.

A secure, durable way to supply the free key, or an independently authorized, validated equivalent input source, is required before further forecasts or missing outcomes can be published. Recover scoring when a verified bounded source becomes available; never retrospectively issue the January 2 forecast after its start.
