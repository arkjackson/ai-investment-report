# AI Daily Investment Report

국내 주식 모의 포트폴리오의 일일 운용보고서를 생성하는 개인 프로젝트입니다. Python이 평가금액·손익·수익률을 계산하고, OpenAI가 분석 결과와 금융 뉴스를 바탕으로 보고서 초안을 작성합니다.

## 1. 구현 기능

- **시장 데이터 수집** — 한국투자증권 Open API로 국내 주식과 KOSPI·KOSDAQ 일봉을 조회합니다. 토큰 캐싱과 파일 잠금으로 중복 발급을 제어합니다.
- **성과 분석** — 거래일·가격·보유 정보를 검증하고, 평가금액, 일일 손익, 일일·누적 수익률, 벤치마크 대비 초과수익률, 종목별 기여도를 계산합니다.
- **뉴스 수집** — Tavily 검색 결과를 발행 시각으로 필터링하고, URL을 정규화해 중복을 제거합니다.
- **보고서 생성·검증** — OpenAI Responses API와 Pydantic으로 응답을 구조화합니다. 수익률 방향, 벤치마크 대비 성과, 최대 기여 종목, 뉴스 ID와 관련 종목을 입력 데이터와 대조합니다. 최종 사용 전 사람이 검토합니다.

## 2. 시스템 아키텍처

```mermaid
flowchart TD
    A["모의 포트폴리오와 시세"] --> B["Python 입력 검증과 성과 계산"]
    B --> D["OpenAI 보고서 초안 생성"]
    C["샘플 뉴스 또는 Tavily 뉴스"] --> D
    D --> E["Pydantic 스키마와 금융 판단·뉴스 참조 검증"]
    E -->|통과| F["Markdown·JSON 저장 및 검토 대기"]
    E -->|보고서 검증 실패| G["rejected.json 저장"]
```

## 3. 실행 방법

Python 3.12 환경에서 저장소를 내려받고 가상환경을 만듭니다.

```bash
git clone https://github.com/arkjackson/ai-investment-report.git
cd ai-investment-report
python -m venv .venv
```

Windows PowerShell에서는 `.\.venv\Scripts\Activate.ps1`, macOS·Linux에서는 `source .venv/bin/activate`로 활성화합니다. `.env.example`을 복사해 저장소 루트에 `.env`를 만듭니다.

의존성은 `python -m pip install -r requirements.txt`로 설치합니다.

### 샘플 모드

`OPENAI_API_KEY`를 설정합니다. 샘플 시세와 뉴스는 저장소에 있으며, 보고서 생성에는 OpenAI API를 호출합니다. `OPENAI_MODEL`의 기본값은 `gpt-4o-mini`입니다.

```bash
python main.py --mode sample
```

### 라이브 모드

샘플 모드 설정에 `KIS_APP_KEY`, `KIS_APP_SECRET`, `TAVILY_API_KEY`를 추가합니다. `KIS_BASE_URL`은 `.env.example`을 참고하세요. 실제 시세와 뉴스를 사용하며 포트폴리오는 모의로 운용합니다.

```bash
# 선택 사항 · API 연결 확인
python -m scripts.check_kis_connection
python -m scripts.check_tavily_connection

# 최초 1회 · 같은 날짜로 초기 시세 수집 및 포트폴리오 생성
python -m scripts.collect_market_data --date 2026-11-30
python -m scripts.initialize_portfolio --date 2026-11-30

# 초기화일 이후의 확정된 과거 거래일 지정
python main.py --mode live --date 2026-12-01
```

초기 시세 수집은 `data/portfolio.json`의 종목을 사용합니다. `data/portfolio_config.json`에서 모의 포트폴리오 구성을 바꿀 때 초기화 대상 종목이 수집 대상에 포함되도록 맞춥니다. `outputs/portfolio_live.json`이 있으면 초기화 명령이 오류를 반환합니다.

### 테스트

```bash
python -m pytest tests/ -v
```

## 4. 산출물

`outputs/{mode}/{report_date}/{run_id}/`에 입력 스냅샷, 분석 결과(`analysis.json`), 실행 상태(`status.json`)를 저장합니다. 보고서 검증이 통과하면 `report.md`와 `report.json`을 저장하고 상태를 `validated_pending_review`로 기록합니다. 생성된 응답이 보고서 검증에 실패하면 검증 내역과 함께 `rejected.json`에 저장합니다.

자동 검증 범위는 구조화된 판단과 뉴스 참조입니다. 실계좌 연동, 주문, 기업행위 반영은 현재 지원 범위 밖입니다.

## 5. 개발 계획

보고서 품질 평가와 리스크 분석 고도화, DB 기반 이력 관리, 생성·배포 스케줄링, 웹 조회·시각화, Docker 및 CI/CD 환경 구축을 계획하고 있습니다.

[MIT License](LICENSE)
