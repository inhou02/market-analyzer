"""
신호 감지 엔진
━━━━━━━━━━━━━━
세력 5단계 사이클 + 천장정리 + 함정 필터 — 핵심 분석 로직
"""

import statistics
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import config


class SignalType(Enum):
    """신호 종류"""
    VOLUME_DRY = "거래량_고갈"            # 1단계→2단계: 관심 사라짐
    CONSOLIDATION = "박스권_횡보"          # 2단계: 매집 환경
    SPRING = "흔들기_감지"                # 3단계: 마지막 털기
    CEILING_CLEAR = "천장정리"            # 3→4단계: 매도벽 제거
    BID_WALL = "매수벽_강화"              # 천장정리: 바닥 받침
    BREAKOUT = "박스_돌파"                # 4단계: 본격 펌핑
    VOLUME_SPIKE = "거래량_폭증"          # 4단계: 거래량 동반
    INSIDER_BUY = "내부자_매수"           # 보조 신호: 큰 손 활동


class TrapType(Enum):
    """함정 종류"""
    FAKE_CEILING = "가짜_천장정리"        # 거래량 미동반 천장정리
    NO_VOLUME = "거래량_미동반"           # 돌파인데 거래량 없음
    BAD_NEWS = "외부변수_악재"            # 뉴스 악재 존재


@dataclass
class Signal:
    """개별 신호"""
    type: SignalType
    strength: float          # 0.0 ~ 1.0 (강도)
    description: str         # 한글 설명
    value: float = 0.0       # 수치 (거래량 배수, 변동폭 등)


@dataclass
class Trap:
    """함정 경고"""
    type: TrapType
    description: str
    severity: str = "주의"   # 주의 / 경고 / 위험


@dataclass
class AnalysisResult:
    """종목 분석 결과"""
    symbol: str
    signals: list[Signal] = field(default_factory=list)
    traps: list[Trap] = field(default_factory=list)
    phase: str = "관망"      # 관망 / 매집 / 흔들기 / 펌핑임박 / 펌핑중
    score: int = 0           # 총 점수 (0~100)
    price: float = 0.0
    avg_volume: float = 0.0
    today_volume: float = 0.0

    @property
    def signal_count(self) -> int:
        return len(self.signals)

    @property
    def has_traps(self) -> bool:
        return len(self.traps) > 0

    @property
    def is_alert_worthy(self) -> bool:
        return (
            self.signal_count >= config.MIN_SIGNALS_FOR_ALERT
            and not any(t.severity == "위험" for t in self.traps)
        )


class SignalEngine:
    """세력 패턴 감지 엔진"""

    def analyze(self, symbol: str, bars: list[dict],
                quote: Optional[dict] = None,
                insider: Optional[dict] = None,
                news_sentiment: Optional[dict] = None) -> AnalysisResult:
        """
        종목 종합 분석
        bars: 일봉 리스트 [{ t, o, h, l, c, v, n, vw }, ...]
        quote: 최신 호가 { ask_price, ask_size, bid_price, bid_size }
        insider: 내부자 감성 { mspr, change }
        news_sentiment: 뉴스 감성 { score, buzz, ... }
        """
        result = AnalysisResult(symbol=symbol)

        if not bars or len(bars) < config.VOLUME_LOOKBACK_DAYS:
            return result

        # 기본 데이터 추출
        closes = [b["c"] for b in bars]
        volumes = [b["v"] for b in bars]
        highs = [b["h"] for b in bars]
        lows = [b["l"] for b in bars]

        result.price = closes[-1]
        result.today_volume = volumes[-1]

        # 평균 거래량 (최근 N일, 오늘 제외)
        lookback_vols = volumes[-(config.VOLUME_LOOKBACK_DAYS + 1):-1]
        if lookback_vols:
            result.avg_volume = statistics.mean(lookback_vols)

        # ━━━ 1. 거래량 분석 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        self._check_volume(result, volumes, lookback_vols)

        # ━━━ 2. 박스권 횡보 감지 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        self._check_consolidation(result, closes, highs, lows)

        # ━━━ 3. 흔들기 (스프링) 감지 ━━━━━━━━━━━━━━━━━━━━━━━━━━
        self._check_spring(result, closes, lows, volumes, lookback_vols)

        # ━━━ 4. 천장정리 감지 (호가 기반) ━━━━━━━━━━━━━━━━━━━━━
        if quote:
            self._check_ceiling_clearing(result, quote, volumes, lookback_vols)

        # ━━━ 5. 박스 돌파 감지 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        self._check_breakout(result, closes, highs, volumes, lookback_vols)

        # ━━━ 6. 내부자 거래 확인 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        if insider:
            self._check_insider(result, insider)

        # ━━━ 7. 외부변수 / 악재 체크 ━━━━━━━━━━━━━━━━━━━━━━━━━
        if news_sentiment:
            self._check_news_trap(result, news_sentiment)

        # ━━━ 종합 점수 & 단계 판정 ━━━━━━━━━━━━━━━━━━━━━━━━━━━
        self._calculate_score(result)
        self._determine_phase(result)

        return result

    # ── 1. 거래량 분석 ──────────────────────────────────────────

    def _check_volume(self, result: AnalysisResult,
                      volumes: list, lookback_vols: list):
        if not lookback_vols or result.avg_volume == 0:
            return

        avg = result.avg_volume
        today_vol = volumes[-1]
        vol_ratio = today_vol / avg

        # 거래량 고갈 = 매집 환경
        recent_5d_avg = statistics.mean(volumes[-6:-1]) if len(volumes) > 5 else avg
        dry_ratio = recent_5d_avg / avg
        if dry_ratio <= config.VOLUME_DRY_THRESHOLD:
            strength = min(1.0, (config.VOLUME_DRY_THRESHOLD - dry_ratio) / 0.2)
            result.signals.append(Signal(
                type=SignalType.VOLUME_DRY,
                strength=strength,
                description=f"최근5일 거래량 평균의 {dry_ratio:.0%} → 관심 소멸 (매집 환경)",
                value=dry_ratio,
            ))

        # 거래량 폭증
        if vol_ratio >= config.VOLUME_SPIKE_THRESHOLD:
            strength = min(1.0, (vol_ratio - config.VOLUME_SPIKE_THRESHOLD) / 3.0)
            result.signals.append(Signal(
                type=SignalType.VOLUME_SPIKE,
                strength=strength,
                description=f"오늘 거래량 평균의 {vol_ratio:.1f}배 폭증",
                value=vol_ratio,
            ))

    # ── 2. 박스권 횡보 감지 ─────────────────────────────────────

    def _check_consolidation(self, result: AnalysisResult,
                             closes: list, highs: list, lows: list):
        n = config.CONSOLIDATION_DAYS
        if len(closes) < n:
            return

        recent_highs = highs[-n:]
        recent_lows = lows[-n:]
        box_high = max(recent_highs)
        box_low = min(recent_lows)

        if box_low == 0:
            return

        range_pct = ((box_high - box_low) / box_low) * 100

        if range_pct <= config.CONSOLIDATION_RANGE_PCT:
            strength = min(1.0, (config.CONSOLIDATION_RANGE_PCT - range_pct) / 3.0)
            result.signals.append(Signal(
                type=SignalType.CONSOLIDATION,
                strength=strength,
                description=f"{n}일간 변동폭 {range_pct:.1f}% — 박스권 횡보 중",
                value=range_pct,
            ))

        # 박스 범위를 result에 저장 (다른 체크에서 사용)
        result._box_high = box_high
        result._box_low = box_low

    # ── 3. 흔들기 (스프링) 감지 ─────────────────────────────────

    def _check_spring(self, result: AnalysisResult,
                      closes: list, lows: list,
                      volumes: list, lookback_vols: list):
        if not hasattr(result, '_box_low'):
            return

        box_low = getattr(result, '_box_low', 0)
        if box_low == 0:
            return

        # 최근 5일 내 박스 하단 이탈 여부
        for i in range(-5, 0):
            if i >= -len(lows):
                low = lows[i]
                close = closes[i]
                drop_pct = ((low - box_low) / box_low) * 100

                if drop_pct <= config.SPRING_DROP_PCT:
                    # 이탈 후 반등했는가?
                    recovery = ((closes[-1] - low) / low) * 100
                    if recovery >= config.SPRING_RECOVERY_PCT:
                        strength = min(1.0, abs(drop_pct) / 5.0)
                        result.signals.append(Signal(
                            type=SignalType.SPRING,
                            strength=strength,
                            description=(
                                f"박스 하단 {drop_pct:.1f}% 이탈 후 "
                                f"{recovery:.1f}% 반등 — 마지막 흔들기"
                            ),
                            value=drop_pct,
                        ))
                        break  # 한번만

    # ── 4. 천장정리 감지 ────────────────────────────────────────

    def _check_ceiling_clearing(self, result: AnalysisResult,
                                quote: dict,
                                volumes: list, lookback_vols: list):
        ask_size = quote.get("ask_size", 0)
        bid_size = quote.get("bid_size", 0)

        if ask_size == 0 and bid_size == 0:
            return

        # 매도호가 얇아짐 (천장정리)
        if bid_size > 0 and ask_size > 0:
            ask_bid_ratio = ask_size / bid_size

            if ask_bid_ratio <= config.ASK_THIN_RATIO:
                strength = min(1.0, (config.ASK_THIN_RATIO - ask_bid_ratio) / 0.3)
                result.signals.append(Signal(
                    type=SignalType.CEILING_CLEAR,
                    strength=strength,
                    description=(
                        f"매도호가/매수호가 비율 {ask_bid_ratio:.2f} "
                        f"— 매도벽 얇아짐 (천장정리)"
                    ),
                    value=ask_bid_ratio,
                ))

            # 매수벽 강화
            if ask_bid_ratio <= 0.5 and bid_size > 100:
                result.signals.append(Signal(
                    type=SignalType.BID_WALL,
                    strength=0.7,
                    description=f"매수벽 {bid_size:,}주 vs 매도 {ask_size:,}주 — 바닥 강화",
                    value=bid_size,
                ))

        # 함정: 가짜 천장정리 체크
        if result.avg_volume > 0:
            vol_ratio = volumes[-1] / result.avg_volume
            ceiling_signals = [s for s in result.signals
                             if s.type == SignalType.CEILING_CLEAR]
            if ceiling_signals and vol_ratio < config.FAKE_CEILING_VOL_MIN:
                result.traps.append(Trap(
                    type=TrapType.FAKE_CEILING,
                    description=(
                        f"천장정리 감지되었으나 거래량 {vol_ratio:.1f}배 — "
                        f"가짜 가능성 (최소 {config.FAKE_CEILING_VOL_MIN}배 필요)"
                    ),
                    severity="경고",
                ))

    # ── 5. 박스 돌파 감지 ───────────────────────────────────────

    def _check_breakout(self, result: AnalysisResult,
                        closes: list, highs: list,
                        volumes: list, lookback_vols: list):
        if not hasattr(result, '_box_high'):
            return

        box_high = getattr(result, '_box_high', 0)
        if box_high == 0:
            return

        current = closes[-1]
        breakout_pct = ((current - box_high) / box_high) * 100

        if breakout_pct >= config.BREAKOUT_PCT:
            vol_ratio = volumes[-1] / result.avg_volume if result.avg_volume > 0 else 0

            if vol_ratio >= config.BREAKOUT_VOLUME_MULT:
                strength = min(1.0, breakout_pct / 5.0)
                result.signals.append(Signal(
                    type=SignalType.BREAKOUT,
                    strength=strength,
                    description=(
                        f"박스 상단 {breakout_pct:.1f}% 돌파 + "
                        f"거래량 {vol_ratio:.1f}배 — 본격 펌핑"
                    ),
                    value=breakout_pct,
                ))
            else:
                # 함정: 거래량 미동반 돌파
                result.traps.append(Trap(
                    type=TrapType.NO_VOLUME,
                    description=(
                        f"박스 돌파 {breakout_pct:.1f}%이나 "
                        f"거래량 {vol_ratio:.1f}배 — 거래량 미동반"
                    ),
                    severity="경고",
                ))

    # ── 6. 내부자 거래 확인 ─────────────────────────────────────

    def _check_insider(self, result: AnalysisResult, insider: dict):
        mspr = insider.get("mspr", 0)
        change = insider.get("change", 0)

        if mspr > 20:  # 내부자 매수 비율 높음
            strength = min(1.0, mspr / 50.0)
            result.signals.append(Signal(
                type=SignalType.INSIDER_BUY,
                strength=strength,
                description=f"내부자 매수비율(MSPR) {mspr:.0f} — 큰 손 매수 신호",
                value=mspr,
            ))

    # ── 7. 외부변수 악재 체크 ───────────────────────────────────

    def _check_news_trap(self, result: AnalysisResult, news: dict):
        score = news.get("score", 0)
        bearish = news.get("bearish", 0)

        if score < -0.3 or bearish > 0.6:
            result.traps.append(Trap(
                type=TrapType.BAD_NEWS,
                description=(
                    f"뉴스 감성 {score:.2f} / 부정비율 {bearish:.0%} — "
                    f"외부 악재 존재 (시나리오 리셋 가능)"
                ),
                severity="위험",
            ))

    # ── 종합 점수 계산 ──────────────────────────────────────────

    def _calculate_score(self, result: AnalysisResult):
        if not result.signals:
            result.score = 0
            return

        # 신호별 가중치
        weights = {
            SignalType.VOLUME_DRY: 10,
            SignalType.CONSOLIDATION: 12,
            SignalType.SPRING: 20,
            SignalType.CEILING_CLEAR: 18,
            SignalType.BID_WALL: 8,
            SignalType.BREAKOUT: 25,
            SignalType.VOLUME_SPIKE: 15,
            SignalType.INSIDER_BUY: 10,
        }

        total = 0
        for sig in result.signals:
            w = weights.get(sig.type, 5)
            total += w * sig.strength

        # 함정 감점
        for trap in result.traps:
            if trap.severity == "위험":
                total -= 30
            elif trap.severity == "경고":
                total -= 15
            else:
                total -= 5

        result.score = max(0, min(100, int(total)))

    # ── 단계 판정 ───────────────────────────────────────────────

    def _determine_phase(self, result: AnalysisResult):
        signal_types = {s.type for s in result.signals}

        if SignalType.BREAKOUT in signal_types:
            result.phase = "펌핑중"
        elif (SignalType.CEILING_CLEAR in signal_types
              and SignalType.SPRING in signal_types):
            result.phase = "펌핑임박"
        elif SignalType.SPRING in signal_types:
            result.phase = "흔들기"
        elif (SignalType.VOLUME_DRY in signal_types
              and SignalType.CONSOLIDATION in signal_types):
            result.phase = "매집"
        elif result.signal_count >= 1:
            result.phase = "관찰"
        else:
            result.phase = "관망"
