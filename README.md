# 🔍 세력 감지 시스템 — 급등 임박 종목 자동 스캐너

미국 주식 시장에서 세력의 매집→흔들기→펌핑 사이클을 자동 감지하고
텔레그램으로 실시간 알림을 보내는 시스템입니다.

---

## 📐 시스템 구조

```
scanner.py          ← 메인 실행 (5분마다 자동 스캔)
├── config.py       ← API 키 + 감지 파라미터 설정
├── data_fetcher.py ← Alpaca + Finnhub 데이터 수집
├── signal_engine.py← 세력 패턴 분석 (핵심 로직)
└── telegram_bot.py ← 텔레그램 알림 발송
```

## 🔑 API 키 발급 (전부 무료)

### 1. Alpaca (가격 + 거래량 + 호가)
1. https://alpaca.markets 가입 (무료)
2. Dashboard → Paper Trading → API Keys
3. `config.py`에 Key/Secret 입력

### 2. Finnhub (내부자 거래 + 뉴스 감성)
1. https://finnhub.io 가입 (무료)
2. Dashboard → API Key 복사
3. `config.py`에 입력

### 3. Telegram Bot (알림 수신)
1. 텔레그램에서 `@BotFather` 검색 → `/newbot` → 토큰 발급
2. 봇에게 아무 메시지 보내기
3. `https://api.telegram.org/bot{토큰}/getUpdates` 접속
4. `chat.id` 값 복사
5. `config.py`에 토큰 + chat_id 입력

---

## 🚀 실행 방법 2가지

### 방법 A: GitHub Actions (추천 — PC 꺼도 자동 실행)

```
1. GitHub에 새 repo 만들기 (Private 추천)
2. 이 폴더 전체를 push
3. Settings → Secrets and variables → Actions → New repository secret
   아래 5개 등록:
```

| Secret 이름 | 값 |
|---|---|
| `ALPACA_API_KEY` | Alpaca API 키 |
| `ALPACA_SECRET_KEY` | Alpaca Secret 키 |
| `FINNHUB_API_KEY` | Finnhub API 키 |
| `TELEGRAM_BOT_TOKEN` | 텔레그램 봇 토큰 |
| `TELEGRAM_CHAT_ID` | 텔레그램 채팅 ID |

```
4. Actions 탭 → "세력 감지 스캐너" → Run workflow (수동 테스트)
5. 미국 장 시간에 5분마다 자동 실행됨 (UTC 14:30~21:00)
```

> 💡 무료 티어: 월 2,000분. 이 스캐너는 월 ~600분 사용 → 넉넉함
> ⚠️ API 키는 절대 코드에 직접 쓰지 말고 반드시 Secrets에 등록!

### 방법 B: 로컬 실행 (내 PC에서)

```bash
# 1. 필수 패키지 설치
pip install -r requirements.txt

# 2. config.py 에 API 키 3개 입력 (YOUR_... 부분)

# 3. 1회 테스트 (한번만 스캔)
python scanner.py --once

# 4. 본격 실행 (5분마다 반복 스캔)
python scanner.py

# 5. 백그라운드 실행 (서버)
nohup python scanner.py > scan.log 2>&1 &
```

---

## 📡 감지하는 신호 7가지

| # | 신호 | 설명 | 단계 |
|---|------|------|------|
| 1 | 거래량 고갈 | 최근5일 거래량 ≤ 평균의 30% | 매집 환경 |
| 2 | 박스권 횡보 | 10일간 변동폭 ≤ 5% | 매집 진행 |
| 3 | 흔들기(스프링) | 박스 하단 이탈 후 반등 | 마지막 털기 |
| 4 | 천장정리 | 매도호가/매수호가 비율 급감 | 펌핑 준비 |
| 5 | 매수벽 강화 | 매수호가 두께 증가 | 바닥 받침 |
| 6 | 박스 돌파 | 박스 상단 돌파 + 거래량 | 본격 펌핑 |
| 7 | 내부자 매수 | MSPR > 20 (내부자 매수 우세) | 보조 확인 |

## ⚠️ 함정 필터 3가지

| 함정 | 감지 방법 | 조치 |
|------|-----------|------|
| 가짜 천장정리 | 호가 정리 + 거래량 부족 | 경고 표시 |
| 거래량 미동반 | 돌파 + 거래량 부족 | 경고 표시 |
| 외부 악재 | 뉴스 감성 점수 부정적 | 알림 차단 |

---

## ⚙️ 파라미터 커스텀 (config.py)

```python
# 더 민감하게 잡고 싶으면 (신호 많이 뜸)
VOLUME_SPIKE_THRESHOLD = 2.0     # 2.5 → 2.0
CONSOLIDATION_RANGE_PCT = 7.0    # 5.0 → 7.0
MIN_SIGNALS_FOR_ALERT = 2        # 3 → 2

# 더 보수적으로 (확실한 것만)
VOLUME_SPIKE_THRESHOLD = 3.0     # 2.5 → 3.0
CONSOLIDATION_RANGE_PCT = 4.0    # 5.0 → 4.0
MIN_SIGNALS_FOR_ALERT = 4        # 3 → 4
```

---

## 📱 텔레그램 알림 예시

```
━━━━━━━━━━━━━━━━━━━━━━━━
🔴 $SMCI  │  펌핑임박  │  점수 72/100
━━━━━━━━━━━━━━━━━━━━━━━━
💰 현재가: $43.25
📊 거래량: 8,234,100 (평균 3,215,600)

🔍 감지 신호
  ▓▓▓░░ 최근5일 거래량 평균의 28% → 관심 소멸
  ▓▓▓▓░ 10일간 변동폭 3.2% — 박스권 횡보 중
  ▓▓▓▓░ 박스 하단 -3.5% 이탈 후 2.1% 반등
  ▓▓▓░░ 매도호가/매수호가 비율 0.31 — 천장정리

🚨 펌핑 임박 — 진입 검토 구간
   거래량 동반 여부 반드시 확인!
```

---

## ⚠️ 주의사항

- 이 시스템은 **분석 보조 도구**이며 투자 자문이 아닙니다
- 무료 API는 15분 지연 데이터일 수 있습니다
- 실제 매매 전 반드시 직접 호가창 + 차트 확인하세요
- 외부 악재(실적 발표, 금리 결정 등) 일정은 별도 확인 필요
