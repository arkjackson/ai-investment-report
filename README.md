
# AI Daily Investment Report

LLM 기반 자산운용 일일 보고서 자동 생성 시스템

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-412991?style=flat-square&logo=openai&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?style=flat-square&logo=pydantic&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white)
![Status](https://img.shields.io/badge/Status-In%20Development-orange?style=flat-square)

## 1. Project Overview

자산운용 업무에서 반복적으로 수행하는 시장 데이터 수집, 포트폴리오 성과 분석, 금융 뉴스 분석 및 일일 운용보고서 작성을 자동화하는 프로젝트입니다.

한국투자증권 Open API와 Tavily API를 통해 금융 데이터를 수집하고, Python으로 산출한 분석 데이터를 OpenAI API에 전달하여 일일 운용보고서를 생성합니다.

금융 업무에서 요구되는 데이터 정확성과 신뢰성을 고려하여 금융 지표 계산과 LLM의 자연어 생성을 분리하고, 단계별 데이터 정합성 검증을 수행하도록 설계했습니다.

> 현재 개발 진행 중이며, 실제 시장 데이터를 활용한 모의 포트폴리오를 기반으로 합니다.


## 2. System Architecture

```mermaid
flowchart TD
    subgraph A["01. Data Collection"]
        direction LR
        KIS["KIS Open API<br/>시장 데이터"]
        PF["Portfolio<br/>모의 포트폴리오"]
        NEWS["Tavily API<br/>금융 뉴스"]
    end

    subgraph B["02. Data Processing"]
        direction TB
        VAL["입력 데이터 검증"]
        ANA["포트폴리오 성과 분석"]
        VAL --> ANA
    end

    subgraph C["03. LLM Generation"]
        direction TB
        LLM["OpenAI Responses API"]
        STR["Pydantic Structured Output"]
        LLM --> STR
    end

    subgraph D["04. Report Validation"]
        CHECK["금융 판단 및 뉴스 출처 검증"]
    end

    subgraph E["05. Report Output"]
        direction LR
        REPORT["Markdown / JSON<br/>담당자 최종 검토"]
        REJECT["Rejected Report<br/>검증 실패 결과 저장"]
    end

    KIS --> VAL
    PF --> VAL
    ANA --> LLM
    NEWS --> LLM
    STR --> CHECK
    CHECK -->|Pass| REPORT
    CHECK -->|Fail| REJECT

    classDef source fill:#f1f5f9,stroke:#94a3b8,color:#334155
    classDef process fill:#dbeafe,stroke:#60a5fa,color:#1e40af
    classDef llm fill:#ede9fe,stroke:#a78bfa,color:#5b21b6
    classDef validate fill:#fef3c7,stroke:#f59e0b,color:#92400e
    classDef success fill:#dcfce7,stroke:#22c55e,color:#166534
    classDef failure fill:#fee2e2,stroke:#f87171,color:#991b1b

    class KIS,PF,NEWS source
    class VAL,ANA process
    class LLM,STR llm
    class CHECK validate
    class REPORT success
    class REJECT failure
```

## 3. Key Features

### Market Data Collection

- 한국투자증권 Open API 기반 국내 주식 및 KOSPI·KOSDAQ 일봉 데이터 수집
- Access Token 캐싱, 파일 잠금 및 재발급 제한 관리
- 거래일 불일치, 누락 데이터 및 비정상 가격 검증

### Portfolio Analytics

- 실제 시장 가격 기반 모의 포트폴리오 초기화
- 총 평가금액, 일일 손익, 일일·누적 수익률 계산
- 벤치마크 대비 초과수익률 분석
- 종목별 투자 비중 및 수익률 기여도 산출

### Financial News Collection

- Tavily API 기반 시장 및 보유 종목 관련 뉴스 수집
- 기사 발행 시각 검증 및 보고서 기준 시각 이후 뉴스 제외
- URL 정규화, 중복 제거 및 고유 뉴스 ID 생성
- 뉴스 수집 상태 및 관련 검색 대상 관리

### LLM Report Generation

- OpenAI Responses API 및 Pydantic Structured Outputs 활용
- 시장 동향, 운용 성과, 주요 뉴스 및 리스크 분석
- 다음 거래일 모니터링 항목 생성
- 모델 정보, 토큰 사용량 및 생성 소요시간 기록

### Data Integrity & Report Validation

| 검증 대상 | 검증 내용 |
|---|---|
| 입력 데이터 | 거래일, 종목 코드, 수량, 가격 |
| 금융 지표 | 평가금액, 손익, 투자 비중, 수익률 기여도 |
| LLM 응답 | 출력 스키마, 수익률 방향, 벤치마크 대비 성과 |
| 종목 분석 | 최대 손익 기여 종목 및 종목 코드 |
| 뉴스 분석 | 뉴스 출처 ID 및 관련 종목 일치 여부 |

검증에 실패한 보고서는 별도로 저장하며, 검증을 통과한 보고서도 담당자의 최종 검토가 필요한 상태로 관리합니다.

## 4. Tech Stack

| Category | Technology |
|---|---|
| Language | Python |
| Market Data | KIS Open API |
| News Collection | Tavily Search API |
| LLM | OpenAI Responses API |
| Data Validation | Pydantic |
| HTTP Communication | Requests |
| Data Storage | JSON |
| Report Format | Markdown |
| Testing | Pytest |

## 5. Project Structure

```text
ai-investment-report/
├── app/
│   ├── analytics/      # 포트폴리오 성과 분석
│   ├── collectors/
│   │   ├── kis/        # 시장 데이터 수집 및 인증
│   │   └── news/       # 금융 뉴스 수집 및 전처리
│   ├── llm/            # 프롬프트, 스키마, 보고서 생성
│   ├── pipeline/       # 데이터 로딩 및 입력 검증
│   ├── portfolio/      # 모의 포트폴리오 초기화
│   └── reports/        # 보고서 검증 및 렌더링
├── data/               # 샘플 데이터 및 설정
├── scripts/            # API 연결 확인 및 데이터 수집
├── tests/              # 단위 테스트
├── .env.example
├── main.py
├── requirements.txt
└── README.md
```

## 6. Getting Started

### Installation

```bash
git clone https://github.com/arkjackson/ai-investment-report.git
cd ai-investment-report

python -m venv .venv
```

가상환경 활성화

```bash
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

의존성 설치

```bash
pip install -r requirements.txt
```

### Environment Variables

`.env.example`을 복사하여 `.env` 파일을 생성하고 API Key를 설정합니다.

```env
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini

KIS_APP_KEY=
KIS_APP_SECRET=
KIS_BASE_URL=https://openapi.koreainvestment.com:9443

TAVILY_API_KEY=
```

### Sample Mode

샘플 데이터를 활용한 보고서 생성 모드입니다.
OpenAI API Key만으로 실행할 수 있습니다.

```bash
python main.py --mode sample
```

### Live Mode

실제 시장 데이터 및 금융 뉴스를 활용한 보고서 생성 모드입니다.

```bash
# API 연결 확인
python -m scripts.check_kis_connection
python -m scripts.check_tavily_connection

# 초기 시장 데이터 수집
python -m scripts.collect_market_data --date 2026-11-30

# 모의 포트폴리오 초기화
python -m scripts.initialize_portfolio --date 2026-11-30

# 일일 운용보고서 생성
python main.py --mode live --date 2026-12-01
```

- 포트폴리오 구성은 `data/portfolio_config.json`에서 설정합니다.
- 초기화 전 `data/portfolio.json`과 설정 파일의 대상 종목을 일치시켜야 합니다.
- 보고서 기준일은 초기화일 이후의 확정된 과거 거래일이어야 합니다.
- 기존 포트폴리오가 존재하면 중복 초기화를 제한합니다.

### Testing

```bash
python -m pytest tests/ -v
```

시장 데이터 처리, 포트폴리오 초기화, 뉴스 수집 및 보고서 검증 로직에 대한 단위 테스트를 제공합니다.

## 7. Report Output

보고서 생성 결과는 실행 단위별로 저장하여 입력 데이터부터 최종 보고서까지 추적할 수 있도록 구성했습니다.

```text
outputs/
└── {mode}/
    └── {report_date}/
        └── {run_id}/
            ├── portfolio.json
            ├── market_data.json
            ├── news.json
            ├── analysis.json
            ├── report.json
            ├── report.md
            └── status.json
```

검증 실패 시 `rejected.json`에 LLM 생성 결과와 검증 내역을 저장합니다.

## 8. Development Roadmap

### Completed

- [x] 한국투자증권 Open API 연동 및 인증 관리
- [x] 모의 포트폴리오 구성 및 성과 분석
- [x] Tavily API 기반 금융 뉴스 수집
- [x] OpenAI API 기반 구조화된 보고서 생성
- [x] 금융 데이터 및 LLM 출력 검증
- [x] Markdown / JSON 보고서 생성 및 실행 이력 관리
- [x] 주요 모듈 단위 테스트 작성

### Planned

- [ ] LLM 보고서 품질 평가 및 개선
- [ ] 포트폴리오 리스크 분석 고도화
- [ ] 데이터베이스 기반 운용 성과 및 보고서 관리
- [ ] 보고서 생성 스케줄링 및 자동 배포
- [ ] 웹 기반 보고서 조회 및 시각화
- [ ] Docker 및 CI/CD 환경 구축

---

## Disclaimer

본 프로젝트는 금융 데이터 처리 및 LLM 기반 업무 자동화 기술을 연구하기 위한 개인 프로젝트입니다.

현재 실제 계좌 연동, 주문 및 기업행위 등을 반영한 운용 기능은 지원하지 않습니다. 자동 검증은 LLM이 생성한 모든 자연어 문장의 정확성을 보장하지 않으며, 생성된 보고서는 사람의 검토가 필요합니다.

## License

MIT License
