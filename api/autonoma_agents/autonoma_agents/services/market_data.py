import yfinance as yf


class MarketDataService:
    def fetch_snapshot(self, ticker: str, period: str = "5d") -> dict:
        t = yf.Ticker(ticker)
        hist = t.history(period=period)
        if hist.empty:
            raise ValueError(f"No market data found for {ticker}")

        close = hist["Close"]
        current = float(close.iloc[-1])
        prev = float(close.iloc[0])
        change_pct = round(((current - prev) / prev) * 100, 2)

        return {
            "ticker": ticker.upper(),
            "current_price": round(current, 2),
            "change_pct": change_pct,
            "volume": int(hist["Volume"].iloc[-1]),
            "period_high": round(float(hist["High"].max()), 2),
            "period_low": round(float(hist["Low"].min()), 2),
        }
