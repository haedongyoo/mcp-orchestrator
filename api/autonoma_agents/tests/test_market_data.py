from unittest.mock import patch, MagicMock
import pytest


def test_fetch_market_snapshot_returns_data():
    from autonoma_agents.services.market_data import MarketDataService

    mock_ticker = MagicMock()
    mock_hist = MagicMock()
    mock_hist.empty = False
    mock_hist.__len__ = lambda self: 5
    mock_hist.__getitem__ = lambda self, key: {
        "Close": MagicMock(iloc=MagicMock(**{"__getitem__": lambda s, i: 150.0 if i == -1 else 145.0})),
        "High": MagicMock(max=lambda: 155.0),
        "Low": MagicMock(min=lambda: 140.0),
        "Volume": MagicMock(iloc=MagicMock(**{"__getitem__": lambda s, i: 1000000})),
    }[key]
    mock_ticker.history.return_value = mock_hist

    with patch("autonoma_agents.services.market_data.yf.Ticker", return_value=mock_ticker):
        svc = MarketDataService()
        result = svc.fetch_snapshot("AAPL", period="5d")

    assert result["ticker"] == "AAPL"
    assert result["current_price"] == 150.0
    assert result["volume"] == 1000000


def test_fetch_market_snapshot_empty_history_raises():
    from autonoma_agents.services.market_data import MarketDataService

    mock_ticker = MagicMock()
    mock_hist = MagicMock()
    mock_hist.empty = True
    mock_ticker.history.return_value = mock_hist

    with patch("autonoma_agents.services.market_data.yf.Ticker", return_value=mock_ticker):
        svc = MarketDataService()
        with pytest.raises(ValueError, match="No market data"):
            svc.fetch_snapshot("FAKE", period="5d")
