"""
데이터 수집 모듈
━━━━━━━━━━━━━━
Alpaca (가격/거래량/호가) + Finnhub (내부자 거래/뉴스) 데이터 수집
"""

import time
import requests
import datetime as dt
from typing import Optional
import config


class AlpacaClient:
    """Alpaca API 클라이언트 — 가격, 거래량, 호가 데이터"""

    def __init__(self):
        self.headers = {
            "APCA-API-KEY-ID": config.ALPACA_API_KEY,
            "APCA-API-SECRET-KEY": config.ALPACA_SECRET_KEY,
        }
        self.data_url = "https://data.alpaca.markets/v2"

    def get_bars(self, symbol: str, days: int = 60, timeframe: str = "1Day") -> list[dict]:
        """
        일봉 데이터 가져오기
        반환: [{ t, o, h, l, c, v, n, vw }, ...]
        """
        end = dt.datetime.now(dt.timezone.utc)
        start = end - dt.timedelta(days=days)

        url = f"{self.data_url}/stocks/{symbol}/bars"
        params = {
            "timeframe": timeframe,
            "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "limit": 1000,
            "adjustment": "raw",
            "feed": "iex",  # 무료 피드
        }
        try:
            resp = requests.get(url, headers=self.headers, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            return data.get("bars", []) or []
        except Exception as e:
            print(f"  [Alpaca] {symbol} bars 에러: {e}")
            return []

    def get_latest_quote(self, symbol: str) -> Optional[dict]:
        """
        최신 호가 데이터 (bid/ask 사이즈 포함)
        반환: { ap, as_, bp, bs, t } (ask price, ask size, bid price, bid size)
        """
        url = f"{self.data_url}/stocks/{symbol}/quotes/latest"
        params = {"feed": "iex"}
        try:
            resp = requests.get(url, headers=self.headers, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            quote = data.get("quote", {})
            return {
                "ask_price": quote.get("ap", 0),
                "ask_size": quote.get("as", 0),
                "bid_price": quote.get("bp", 0),
                "bid_size": quote.get("bs", 0),
                "timestamp": quote.get("t", ""),
            }
        except Exception as e:
            print(f"  [Alpaca] {symbol} quote 에러: {e}")
            return None

    def get_snapshot(self, symbol: str) -> Optional[dict]:
        """
        스냅샷 데이터 (현재가 + 일봉 + 거래량 한방에)
        """
        url = f"{self.data_url}/stocks/{symbol}/snapshot"
        params = {"feed": "iex"}
        try:
            resp = requests.get(url, headers=self.headers, params=params, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"  [Alpaca] {symbol} snapshot 에러: {e}")
            return None

    def get_multi_bars(self, symbols: list[str], days: int = 60) -> dict:
        """
        여러 종목 일봉 데이터 한번에 가져오기
        반환: { "AAPL": [...bars], "TSLA": [...bars], ... }
        """
        end = dt.datetime.now(dt.timezone.utc)
        start = end - dt.timedelta(days=days)

        url = f"{self.data_url}/stocks/bars"
        params = {
            "symbols": ",".join(symbols),
            "timeframe": "1Day",
            "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "limit": 10000,
            "adjustment": "raw",
            "feed": "iex",
        }
        try:
            resp = requests.get(url, headers=self.headers, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            return data.get("bars", {})
        except Exception as e:
            print(f"  [Alpaca] multi_bars 에러: {e}")
            return {}


class FinnhubClient:
    """Finnhub API 클라이언트 — 내부자 거래, 뉴스, 감성분석"""

    def __init__(self):
        self.base_url = "https://finnhub.io/api/v1"
        self.token = config.FINNHUB_API_KEY

    def _get(self, endpoint: str, params: dict = None) -> dict:
        params = params or {}
        params["token"] = self.token
        try:
            resp = requests.get(
                f"{self.base_url}/{endpoint}", params=params, timeout=10
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"  [Finnhub] {endpoint} 에러: {e}")
            return {}

    def get_insider_sentiment(self, symbol: str) -> dict:
        """
        내부자 거래 감성 (MSPR: Monthly Share Purchase Ratio)
        MSPR > 0 = 내부자 매수 우세, < 0 = 매도 우세
        """
        today = dt.date.today()
        from_date = today - dt.timedelta(days=90)
        data = self._get("stock/insider-sentiment", {
            "symbol": symbol,
            "from": from_date.strftime("%Y-%m-%d"),
            "to": today.strftime("%Y-%m-%d"),
        })
        records = data.get("data", [])
        if not records:
            return {"mspr": 0, "change": 0}

        latest = records[-1]
        return {
            "mspr": latest.get("mspr", 0),
            "change": latest.get("change", 0),
        }

    def get_insider_transactions(self, symbol: str) -> list[dict]:
        """최근 내부자 거래 내역"""
        data = self._get("stock/insider-transactions", {"symbol": symbol})
        return data.get("data", [])[:10]  # 최근 10건

    def get_news_sentiment(self, symbol: str) -> dict:
        """
        뉴스 감성 분석 — 악재 감지용
        반환: { buzz, sentiment, sector_avg_sentiment }
        """
        data = self._get("news-sentiment", {"symbol": symbol})
        if not data or "sentiment" not in data:
            return {"score": 0, "buzz": 0}

        sentiment = data.get("sentiment", {})
        buzz = data.get("buzz", {})
        return {
            "score": sentiment.get("score", 0),
            "bullish": sentiment.get("bullishPercent", 0),
            "bearish": sentiment.get("bearishPercent", 0),
            "buzz_weekly": buzz.get("weeklyAverage", 0),
            "articles_week": buzz.get("articlesInLastWeek", 0),
        }

    def get_company_news(self, symbol: str, days: int = 7) -> list[dict]:
        """최근 N일 뉴스 헤드라인 (외부변수/악재 체크)"""
        today = dt.date.today()
        from_date = today - dt.timedelta(days=days)
        data = self._get("company-news", {
            "symbol": symbol,
            "from": from_date.strftime("%Y-%m-%d"),
            "to": today.strftime("%Y-%m-%d"),
        })
        if isinstance(data, list):
            return data[:10]
        return []


class RateLimiter:
    """API 호출 속도 제한기"""

    def __init__(self, calls_per_minute: int = 55):
        self.interval = 60.0 / calls_per_minute
        self.last_call = 0.0

    def wait(self):
        elapsed = time.time() - self.last_call
        if elapsed < self.interval:
            time.sleep(self.interval - elapsed)
        self.last_call = time.time()


# 전역 클라이언트 인스턴스
alpaca = AlpacaClient()
finnhub = FinnhubClient()
rate_limiter = RateLimiter(calls_per_minute=55)
