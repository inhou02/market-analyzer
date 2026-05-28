"""
텔레그램 알림 모듈
━━━━━━━━━━━━━━━━
급등 임박 신호 → 텔레그램 메시지 자동 발송
"""

import requests
import config
from signal_engine import AnalysisResult, TrapType


class TelegramBot:
    """텔레그램 봇 알림 발송"""

    def __init__(self):
        self.token = config.TELEGRAM_BOT_TOKEN
        self.chat_id = config.TELEGRAM_CHAT_ID
        self.api_url = f"https://api.telegram.org/bot{self.token}"

    def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        """메시지 발송"""
        try:
            resp = requests.post(
                f"{self.api_url}/sendMessage",
                json={
                    "chat_id": self.chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                    "disable_web_page_preview": True,
                },
                timeout=10,
            )
            return resp.status_code == 200
        except Exception as e:
            print(f"  [Telegram] 발송 실패: {e}")
            return False

    def send_alert(self, result: AnalysisResult) -> bool:
        """분석 결과 → 포맷팅된 알림 발송"""
        msg = self._format_alert(result)
        return self.send_message(msg)

    def send_scan_summary(self, results: list[AnalysisResult]) -> bool:
        """스캔 요약 발송"""
        alerts = [r for r in results if r.is_alert_worthy]
        watch = [r for r in results if r.signal_count >= 2 and not r.is_alert_worthy]

        if not alerts and not watch:
            return True  # 아무것도 없으면 조용히

        msg = self._format_summary(alerts, watch)
        return self.send_message(msg)

    # ── 포맷팅 ──────────────────────────────────────────────────

    def _format_alert(self, r: AnalysisResult) -> str:
        """개별 종목 알림 포맷"""
        phase_emoji = {
            "관망": "⚪", "관찰": "🔵", "매집": "🟡",
            "흔들기": "🟠", "펌핑임박": "🔴", "펌핑중": "🟣",
        }
        emoji = phase_emoji.get(r.phase, "⚪")

        # 헤더
        lines = [
            f"{'━' * 24}",
            f"{emoji} <b>${r.symbol}</b>  │  {r.phase}  │  점수 {r.score}/100",
            f"{'━' * 24}",
            f"💰 현재가: ${r.price:,.2f}",
            f"📊 거래량: {r.today_volume:,.0f} (평균 {r.avg_volume:,.0f})",
            "",
        ]

        # 감지된 신호
        if r.signals:
            lines.append("🔍 <b>감지 신호</b>")
            for sig in r.signals:
                bar = self._strength_bar(sig.strength)
                lines.append(f"  {bar} {sig.description}")
            lines.append("")

        # 함정 경고
        if r.traps:
            lines.append("⚠️ <b>함정 경고</b>")
            for trap in r.traps:
                sev_icon = {"주의": "🟡", "경고": "🟠", "위험": "🔴"}.get(
                    trap.severity, "🟡"
                )
                lines.append(f"  {sev_icon} [{trap.severity}] {trap.description}")
            lines.append("")

        # 판정
        if r.phase == "펌핑임박":
            lines.append("🚨 <b>펌핑 임박 — 진입 검토 구간</b>")
            lines.append("   거래량 동반 여부 반드시 확인!")
        elif r.phase == "펌핑중":
            lines.append("🟣 <b>본격 펌핑 진행 중 — 추격 매수 주의</b>")
        elif r.phase == "매집":
            lines.append("🟡 <b>매집 구간 — 모니터링 유지</b>")

        return "\n".join(lines)

    def _format_summary(self, alerts: list[AnalysisResult],
                        watch: list[AnalysisResult]) -> str:
        """스캔 요약 포맷"""
        lines = [
            f"{'━' * 28}",
            "📡 <b>세력 감지 스캔 결과</b>",
            f"{'━' * 28}",
            "",
        ]

        if alerts:
            lines.append(f"🚨 <b>알림 대상 ({len(alerts)}종목)</b>")
            for r in sorted(alerts, key=lambda x: x.score, reverse=True):
                phase_emoji = {
                    "매집": "🟡", "흔들기": "🟠",
                    "펌핑임박": "🔴", "펌핑중": "🟣",
                }.get(r.phase, "🔵")
                lines.append(
                    f"  {phase_emoji} <b>${r.symbol}</b> "
                    f"│ {r.phase} │ {r.score}점 │ "
                    f"신호 {r.signal_count}개"
                )
            lines.append("")

        if watch:
            lines.append(f"👀 <b>관찰 대상 ({len(watch)}종목)</b>")
            for r in sorted(watch, key=lambda x: x.score, reverse=True):
                lines.append(
                    f"  🔵 ${r.symbol} │ {r.phase} │ {r.score}점"
                )
            lines.append("")

        if not alerts:
            lines.append("✅ 현재 급등 임박 신호 없음 — 다음 스캔 대기")

        lines.append(f"\n🔄 {config.SCAN_INTERVAL_SECONDS // 60}분 후 재스캔")
        return "\n".join(lines)

    @staticmethod
    def _strength_bar(strength: float) -> str:
        """강도 시각화 바"""
        filled = int(strength * 5)
        return "▓" * filled + "░" * (5 - filled)


# 전역 봇 인스턴스
bot = TelegramBot()
