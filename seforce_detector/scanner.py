"""
메인 스캐너
━━━━━━━━━━
전체 시스템 실행 — 데이터 수집 → 분석 → 알림
"""

import time
import signal
import sys
import datetime as dt
from data_fetcher import alpaca, finnhub, rate_limiter
from signal_engine import SignalEngine, AnalysisResult
from telegram_bot import bot
import config


class SeforceScanner:
    """세력 감지 메인 스캐너"""

    def __init__(self):
        self.engine = SignalEngine()
        self.running = True
        self.scan_count = 0

        # 종료 시그널 핸들링 (Ctrl+C)
        signal.signal(signal.SIGINT, self._shutdown)
        signal.signal(signal.SIGTERM, self._shutdown)

    def _shutdown(self, signum, frame):
        print("\n🛑 스캐너 종료 중...")
        self.running = False

    def run(self):
        """무한 루프 스캔 시작"""
        print("=" * 50)
        print("🚀 세력 감지 시스템 시작")
        print(f"   종목: {len(config.WATCHLIST)}개")
        print(f"   주기: {config.SCAN_INTERVAL_SECONDS}초")
        print(f"   최소 알림 신호: {config.MIN_SIGNALS_FOR_ALERT}개")
        print("=" * 50)

        # 시작 알림
        bot.send_message(
            f"🚀 <b>세력 감지 시스템 시작</b>\n"
            f"📋 감시 종목: {len(config.WATCHLIST)}개\n"
            f"⏱ 스캔 주기: {config.SCAN_INTERVAL_SECONDS // 60}분\n"
            f"🕐 시작 시각: {dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

        while self.running:
            try:
                self.scan_count += 1
                self._run_scan()

                # 다음 스캔까지 대기
                print(f"\n⏳ {config.SCAN_INTERVAL_SECONDS}초 후 재스캔...\n")
                for _ in range(config.SCAN_INTERVAL_SECONDS):
                    if not self.running:
                        break
                    time.sleep(1)

            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"❌ 스캔 에러: {e}")
                time.sleep(60)  # 에러 시 1분 대기

        print("👋 스캐너 종료 완료")

    def _run_scan(self):
        """1회 스캔 실행"""
        now = dt.datetime.now().strftime("%H:%M:%S")
        print(f"\n{'─' * 50}")
        print(f"📡 스캔 #{self.scan_count} 시작 [{now}]")
        print(f"{'─' * 50}")

        results: list[AnalysisResult] = []

        # 일봉 데이터 배치 수집 (효율적)
        print("📦 일봉 데이터 수집 중...")
        all_bars = self._fetch_all_bars()

        for symbol in config.WATCHLIST:
            if not self.running:
                break

            bars = all_bars.get(symbol, [])
            if not bars:
                print(f"  ⏭ {symbol}: 데이터 없음")
                continue

            # 호가 데이터
            rate_limiter.wait()
            quote = alpaca.get_latest_quote(symbol)

            # Finnhub 데이터 (속도 제한 조심)
            rate_limiter.wait()
            insider = finnhub.get_insider_sentiment(symbol)

            rate_limiter.wait()
            news_sentiment = finnhub.get_news_sentiment(symbol)

            # 분석
            result = self.engine.analyze(
                symbol=symbol,
                bars=bars,
                quote=quote,
                insider=insider,
                news_sentiment=news_sentiment,
            )
            results.append(result)

            # 개별 결과 출력
            self._print_result(result)

            # 즉시 알림 (펌핑임박 / 펌핑중)
            if result.is_alert_worthy and result.phase in ("펌핑임박", "펌핑중"):
                bot.send_alert(result)

        # 스캔 요약 알림
        bot.send_scan_summary(results)

        # 터미널 요약
        self._print_summary(results)

    def _fetch_all_bars(self) -> dict:
        """모든 종목 일봉 데이터 배치 수집"""
        all_bars = {}
        # Alpaca 멀티 바 API는 한번에 여러 종목 지원
        batch_size = 10
        for i in range(0, len(config.WATCHLIST), batch_size):
            batch = config.WATCHLIST[i:i + batch_size]
            rate_limiter.wait()
            batch_bars = alpaca.get_multi_bars(batch, days=60)
            all_bars.update(batch_bars)
            print(f"  ✓ {len(batch)}종목 수집 완료 ({i + len(batch)}/{len(config.WATCHLIST)})")

        return all_bars

    def _print_result(self, r: AnalysisResult):
        """개별 결과 터미널 출력"""
        if r.signal_count == 0:
            return  # 신호 없으면 조용히

        phase_icon = {
            "관망": "⚪", "관찰": "🔵", "매집": "🟡",
            "흔들기": "🟠", "펌핑임박": "🔴", "펌핑중": "🟣",
        }.get(r.phase, "⚪")

        print(f"\n  {phase_icon} {r.symbol:6s} │ {r.phase:5s} │ "
              f"점수 {r.score:3d} │ 신호 {r.signal_count}개", end="")

        if r.traps:
            trap_types = ", ".join(t.type.value for t in r.traps)
            print(f" │ ⚠ {trap_types}", end="")

        print()

        for sig in r.signals:
            bar = "▓" * int(sig.strength * 5) + "░" * (5 - int(sig.strength * 5))
            print(f"      {bar} {sig.type.value}: {sig.description}")

    def _print_summary(self, results: list[AnalysisResult]):
        """스캔 종합 요약"""
        alerts = [r for r in results if r.is_alert_worthy]
        with_signals = [r for r in results if r.signal_count > 0]

        print(f"\n{'═' * 50}")
        print(f"📊 스캔 #{self.scan_count} 완료")
        print(f"   총 {len(results)}종목 스캔 │ "
              f"신호감지 {len(with_signals)}종목 │ "
              f"알림발송 {len(alerts)}종목")

        if alerts:
            print(f"\n   🚨 주목 종목:")
            for r in sorted(alerts, key=lambda x: x.score, reverse=True):
                print(f"      ${r.symbol} — {r.phase} ({r.score}점)")

        print(f"{'═' * 50}")


def run_once():
    """1회만 스캔 (테스트용)"""
    scanner = SeforceScanner()
    scanner._run_scan()


def main():
    """메인 실행"""
    if len(sys.argv) > 1 and sys.argv[1] == "--once":
        run_once()
    else:
        scanner = SeforceScanner()
        scanner.run()


if __name__ == "__main__":
    main()
