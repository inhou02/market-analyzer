"""
세력 감지 시스템 — 설정 파일
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
▶ GitHub Actions: Settings → Secrets 에 키 등록하면 자동으로 읽힘
▶ 로컬 실행: 아래 "YOUR_..." 부분에 직접 입력해도 됨
"""
import os

# ── Alpaca API (무료 가입: https://alpaca.markets) ──────────────
ALPACA_API_KEY = os.environ.get("ALPACA_API_KEY", "YOUR_ALPACA_API_KEY")
ALPACA_SECRET_KEY = os.environ.get("ALPACA_SECRET_KEY", "YOUR_ALPACA_SECRET_KEY")
ALPACA_BASE_URL = "https://paper-api.alpaca.markets"

# ── Finnhub API (무료 가입: https://finnhub.io) ─────────────────
FINNHUB_API_KEY = os.environ.get("FINNHUB_API_KEY", "YOUR_FINNHUB_API_KEY")

# ── Telegram Bot ─────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "YOUR_TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "YOUR_TELEGRAM_CHAT_ID")

# ── 스캔 대상 종목 리스트 ────────────────────────────────────────
# 원하는 티커 추가/삭제 자유
WATCHLIST = [
    "UUU",   # Universal Security
    "PMI",   # Pagaya Technologies
    "ARAY",  # Accuray
    "GPUS",  # Giga-tronics
    "GOVX",  # GovX
    "XXII",  # 22nd Century Group
    "NXXT",  # Nexxt
    "BNKK",  # Bankers Bancorp
    "CLDI",  # Cloudastructure
    "STIM",  # Neuronetics
    "OLB",   # OLB Group
    "RENX",  # Renal Analytics
    "ALZN",  # Alzamend Neuro
    "VEEE",  # Twin Vee PowerCats
    "QUCY",  # Quency
    "FRMM",  # First Mining Gold
]

# ── 감지 파라미터 ────────────────────────────────────────────────

# [1] 거래량 이상 감지
VOLUME_LOOKBACK_DAYS = 20          # 평균 거래량 계산 기간 (일)
VOLUME_SPIKE_THRESHOLD = 2.0       # 평균 대비 N배 이상 = 이상 거래량
VOLUME_DRY_THRESHOLD = 0.3         # 평균 대비 N배 이하 = 거래량 고갈 (매집 환경)

# [2] 박스권 횡보 감지
CONSOLIDATION_DAYS = 10            # 최소 횡보 일수
CONSOLIDATION_RANGE_PCT = 7.0      # 최고-최저 변동폭 N% 이내 = 박스권

# [3] 흔들기(스프링) 감지
SPRING_DROP_PCT = -2.0             # 박스권 하단 이탈 후 N% 이상 하락
SPRING_RECOVERY_PCT = 1.5          # 이탈 후 N% 이상 반등 = 흔들기 확인

# [4] 천장정리 감지 (호가 기반 — Alpaca quote 데이터)
ASK_THIN_RATIO = 0.4              # 매도호가 두께가 평소의 N배 이하 = 매도벽 감소
BID_THICK_RATIO = 1.8             # 매수호가 두께가 평소의 N배 이상 = 바닥 강화

# [5] 돌파 감지
BREAKOUT_PCT = 2.0                 # 박스 상단 N% 돌파 = 본격 펌핑 시작
BREAKOUT_VOLUME_MULT = 2.0         # 돌파 시 거래량이 평균의 N배 이상

# [6] 가짜 신호 필터
MIN_SIGNALS_FOR_ALERT = 2          # 최소 N개 신호 동시 발화 시에만 알림
FAKE_CEILING_VOL_MIN = 1.5        # 천장정리인데 거래량이 평균의 N배 미만 = 가짜

# [7] 스캔 주기
SCAN_INTERVAL_SECONDS = 300        # 5분마다 스캔 (초 단위)
