# Validation Plan – Genesis 2.0 Singularity

## 1. Data Pipeline – Member B
**Validator:** Member A

- Verify that data covers at least 50 NSE stocks.
- Verify historical coverage of approximately 5 years.
- Check that prices are adjusted for stock splits and bonuses.
- Check for duplicate date-ticker records and missing values.
- Verify that OHLC values are logically consistent.
- Confirm that the final `prices.csv` follows the required schema.

## 2. Backtesting Engine – Member B
**Validator:** Member C

- Verify buy and sell signal execution.
- Check transaction costs and slippage.
- Verify portfolio cash and position calculations.
- Test performance metrics and benchmark comparisons.
- Check that results are reproducible.

## 3. Exchange and Matching Engine – Member C
**Validator:** Member A

- Test order submission and cancellation.
- Verify price-time priority.
- Test matching of buy and sell orders.
- Check order book consistency.

## 4. Market-Making Bots – Member C
**Validator:** Member B

- Verify order placement and cancellation.
- Check inventory and risk limits.
- Test bot behaviour across different market conditions.

## 5. Research and Strategy – Member A
**Validator:** Member C

- Verify alpha calculations.
- Check for look-ahead bias.
- Validate strategy performance on unseen data.

---

All validation should be documented, and issues should be fixed before merging the corresponding work into the main branch.
