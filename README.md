# AI Daily Investment Report

LLM 기반 자산운용 일일 보고서 자동 생성 시스템

[![CI](https://github.com/arkjackson/ai-investment-report/actions/workflows/ci.yml/badge.svg)](https://github.com/arkjackson/ai-investment-report/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-API-412991)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

## 1. Project Overview

자산운용 업무에서 반복적으로 수행하는 시장 데이터 수집,
포트폴리오 성과 분석, 금융 뉴스 수집 및 일일 운용보고서 작성을
자동화하는 프로젝트입니다.

한국투자증권 Open API와 Tavily API를 통해 데이터를 수집하고,
Python으로 산출한 분석 데이터를 OpenAI API에 전달하여
구조화된 운용보고서를 생성합니다.

금융 데이터의 정확성과 시스템의 안정성을 고려하여
금융 지표 산출과 LLM의 자연어 생성을 분리하고,
단계별 데이터 정합성 검증 및 장애 복구 기능을 구현했습니다.

## 2. System Architecture

```mermaid
flowchart TD
    A["Scheduler / CLI"] --> B["실행 조건 확인 및 동시성 제어"]

    B --> C["데이터 수집 및 로딩"]

    KIS["KIS Open API"] --> C
    TAVILY["Tavily API"] --> C
    PORT["Portfolio Data"] --> C

    C --> D["입력 데이터 검증"]
    D --> E["Portfolio Analytics"]
    E --> F["OpenAI Structured Outputs"]
    F --> G{"Report Validation"}

    G -->|검증 실패 · 최대 1회 재생성| F
    G -->|최종 실패| H["실패 결과 및 이력 저장"]
    G -->|검증 성공| I["JSON / Markdown Report"]

    H --> J[("PostgreSQL")]
    I --> J

    J --> K["FastAPI"]
    K --> L["Streamlit Dashboard"]
```

## 3. Key Features

| 구분 | 주요 기능 |
|---|---|
| Market Data | 국내 주식 및 KOSPI·KOSDAQ 일봉 수집, 토큰 캐싱 및 재발급 관리 |
| Portfolio Analytics | 평가금액, 일일·누적 수익률, 초과수익률, 종목별 수익률 기여도 산출 |
| News Collection | 금융 뉴스 수집, 발행 시각 검증, 중복 제거, 출처 ID 관리 |
| LLM Generation | 구조화된 운용보고서 생성, 토큰 사용량 및 생성 이력 관리 |
| Data Validation | 입력 데이터, 금융 지표, LLM 출력 및 뉴스 출처 정합성 검증 |
| Data Persistence | PostgreSQL 저장, 트랜잭션 관리 및 저장 실패 복구 |
| Scheduling | 거래일 확인, 정기 실행, 중복 실행 및 동시성 제어 |
| Dashboard | 운용 성과 시각화, 보고서 조회·다운로드, 실행 이력 모니터링 |

## Dashboard

### Portfolio Performance

![Portfolio Performance](docs/screenshots/performance.png)

### Daily Investment Report

![Daily Investment Report](docs/screenshots/report.png)

### System Monitoring

![System Monitoring](docs/screenshots/monitoring.png)

## 4. Engineering Highlights

### Data Integrity

- 금융 지표는 Python으로 계산하고 LLM은 자연어 분석을 담당하도록 분리
- 평가금액, 손익, 투자 비중 및 수익률 기여도 검증
- LLM 출력의 수익률 방향, 종목 코드 및 뉴스 출처 검증

### Reliability & Recovery

- 보고서 검증 실패 시 기존 분석 데이터를 재사용하여 최대 1회 재생성
- 입력 데이터, 분석 결과, 생성 결과 및 검증 내역을 실행 단위별로 저장
- DB 저장 실패 시 기존 보고서 파일을 활용한 복구 기능 구현
- 트랜잭션 및 DB 제약조건을 통한 부분 저장 방지

### Automation & Concurrency Control

- APScheduler 기반 평일 21:30(KST) 자동 실행
- 거래일 확인 및 동일 보고서 중복 생성 방지
- PostgreSQL Advisory Lock 기반 동시 실행 제어
- Docker Compose 기반 실행 환경 구성 및 GitHub Actions CI 검증

## 5. Tech Stack

| Category | Technology |
|---|---|
| Language | Python |
| External API | KIS Open API, Tavily Search API |
| LLM | OpenAI Responses API, Pydantic |
| Data Processing | Pandas |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Backend | FastAPI |
| Dashboard | Streamlit |
| Scheduling | APScheduler |
| Infrastructure | Docker, Docker Compose |
| Testing & CI | Pytest, GitHub Actions |

## 6. Getting Started

### Environment Setup

```powershell
git clone https://github.com/arkjackson/ai-investment-report.git
cd ai-investment-report

Copy-Item .env.example .env
New-Item -ItemType Directory -Force outputs | Out-Null
```

`.env` 파일에 DB 비밀번호 및 API Key를 설정합니다.

- 공통: `DB_PASSWORD`, `OPENAI_API_KEY`
- Live Mode: `KIS_APP_KEY`, `KIS_APP_SECRET`, `TAVILY_API_KEY`

기존 `.env` 파일이 있는 경우 덮어쓰지 않습니다.

### Run with Docker

```powershell
docker compose build scheduler
docker compose up -d db migrate api dashboard
```

| Service | URL |
|---|---|
| Dashboard | http://localhost:8501 |
| API Documentation | http://localhost:8000/docs |
| Health Check | http://localhost:8000/health |

### Sample Mode

샘플 데이터를 활용하여 보고서 생성 기능을 확인합니다.
OpenAI API 호출 비용이 발생할 수 있습니다.

```powershell
docker compose run --rm scheduler python main.py --mode sample
```

대시보드에서 데이터 모드를 `테스트 데이터`로 선택합니다.

### Live Mode

실제 금융 데이터를 기반으로 모의 포트폴리오 운용보고서를 생성합니다.

```powershell
# 초기 시장 데이터 수집
docker compose run --rm scheduler python -m scripts.collect_market_data --date 2026-12-18

# 모의 포트폴리오 초기화
docker compose run --rm scheduler python -m scripts.initialize_portfolio --date 2026-12-18

# 일일 운용보고서 생성
docker compose run --rm scheduler python -m scripts.run_scheduler --once --date 2026-12-21

# 정기 실행 활성화
docker compose up -d scheduler
```

- 날짜는 실행 환경에 맞는 확정 거래일로 변경해야 합니다.
- `data/portfolio.json`과 `data/portfolio_config.json`의 대상 종목을 일치시켜야 합니다.
- 기존 포트폴리오가 있는 경우 초기화를 다시 수행하지 않습니다.
- 기존 KIS 토큰이 있는 경우 API 호출 전에 토큰 캐시를 이전해야 합니다.
- 자동 실행을 위해 Docker 환경이 실행 중이어야 합니다.

## 7. Testing

| Test | Result |
|---|---:|
| Unit Tests | 114 Passed |
| PostgreSQL Integration Tests | 5 Passed |
| Total | 119 Passed |

2026-12-22 기준 GitHub Actions 실행 결과입니다.

CI는 Docker 이미지 빌드, 의존성 검사, 모듈 Import 검사,
DB 마이그레이션, 단위 테스트 및 PostgreSQL 통합 테스트를 수행합니다.

단위 테스트에서는 외부 API 호출을 모의 처리합니다.

## 8. Limitations

- 실제 계좌가 아닌 실제 시장 데이터 기반 모의 포트폴리오를 사용합니다.
- 주문, 거래 비용 및 기업행위는 반영하지 않습니다.
- 자동 검증을 통과하더라도 LLM 자연어 분석에 대한 사람의 검토가 필요합니다.
- 로컬 Docker 기반 실행 환경이며 클라우드 배포 및 사용자 인증은 지원하지 않습니다.

## License

[MIT License](LICENSE)