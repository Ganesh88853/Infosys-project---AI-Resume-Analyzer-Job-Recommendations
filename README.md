# 🤖 AI Resume Analyzer & Job Recommendation System

<div align="center">

![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)
![Streamlit](https://img.shields.io/badge/Streamlit-1.38+-red?logo=streamlit)
![Google Gemini](https://img.shields.io/badge/Google%20Gemini-AI-green?logo=google)
![LinkedIn](https://img.shields.io/badge/LinkedIn-Jobs-0A66C2?logo=linkedin)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?logo=sqlite)
![Tests](https://img.shields.io/badge/Tests-98%20passing-brightgreen)

**Upload your resume → Get AI analysis → Discover matched LinkedIn jobs**

[Live Demo](#) · [Deployment Guide](deployment_guide.md) · [User Manual](user_manual.md)

</div>

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 📄 **Resume Upload** | PDF, DOCX, TXT — multi-format parsing |
| 🤖 **AI Analysis** | Google Gemini-powered skills extraction, scoring, recommendations |
| 💼 **LinkedIn Jobs** | Real-time scraping via Guest API + Selenium (no auth needed) |
| 🎯 **Smart Matching** | 4-signal scoring: Skills 50% · Experience 25% · Education 15% · Responsibilities 10% |
| 📊 **Dashboard** | Plotly charts, radar graphs, match breakdowns |
| 🔐 **Auth System** | bcrypt registration/login with SQLite sessions |
| 🔍 **Job Filters** | Location, remote, salary, experience, grade filters |
| 📬 **Application Tracking** | Save, apply, track status per job |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Streamlit Frontend                    │
│  app.py · dashboard · resume_upload · job_recommendations│
│  job_search_preferences · recommendations               │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│                    Backend Modules                       │
│  auth.py · resume_parser.py · llm_analyzer.py           │
│  job_scraper.py · job_matcher.py · recommendation_engine │
└────────────────────┬────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────┐
│                   Data Layer                            │
│  SQLite (WAL mode) · data/database.db                   │
│  Tables: users · resume_analysis · scraped_jobs ·       │
│          job_search_prefs · saved_jobs · app_history    │
└─────────────────────────────────────────────────────────┘
```

### Job Scraping Pipeline (3 Tiers)

```
LinkedIn Selenium (auth)  →  LinkedIn Guest API  →  Remotive API  →  Curated Pool
         Tier 1                    Tier 1.5              Tier 2          Tier 3
   (needs cookies)           (no auth needed!)        (free API)     (always works)
```

---

## 🚀 Quick Start

### 1. Clone & Setup

```bash
git clone https://github.com/yourname/AI-Resume_Analyzer.git
cd AI-Resume_Analyzer
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY
```

`.env` required variables:
```env
GEMINI_API_KEY=your_google_gemini_api_key_here
DATABASE_PATH=data/database.db
SCRAPER_HEADLESS=true
LOG_LEVEL=INFO
```

### 3. Run the App

```bash
streamlit run app.py
```

Open **http://localhost:8501** in your browser.

---

## 📁 Project Structure

```
AI-Resume_Analyzer/
├── app.py                          # Main Streamlit entry point
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment template
├── .gitignore
│
├── backend/                        # Core business logic
│   ├── auth.py                     # Registration, login, bcrypt
│   ├── resume_parser.py            # PDF/DOCX text extraction
│   ├── llm_analyzer.py             # Google Gemini AI analysis
│   ├── job_scraper.py              # LinkedIn + Remotive scraping
│   ├── job_matcher.py              # Resume-job matching engine
│   ├── recommendation_engine.py    # Ranking + tips generation
│   └── scraper.py                  # Selenium LinkedIn driver
│
├── frontend/                       # Streamlit UI pages
│   ├── dashboard.py
│   ├── resume_upload.py
│   ├── job_recommendations.py      # Premium job cards UI
│   ├── job_search_preferences.py   # Search config UI
│   └── recommendations.py         # Quick recommendations
│
├── utils/                          # Shared utilities
│   ├── database.py                 # SQLite connection + schema
│   ├── helpers.py                  # Format/display helpers
│   └── validators.py               # Input validation
│
├── data/                           # Runtime data
│   ├── database.db                 # SQLite database
│   └── sessions/                   # LinkedIn cookie files
│       └── linkedin_cookies.pkl
│
├── logs/                           # Application logs
├── tests/                          # QA test suite
│   └── test_suite.py               # 98 tests (100% passing)
│
├── deployment_guide.md
├── user_manual.md
├── presentation_outline.md
└── README.md
```

---

## 🧪 Testing

```bash
# Run full test suite
pytest tests/test_suite.py -v

# With coverage report
pytest tests/test_suite.py --cov=backend --cov=utils --cov-report=html

# Run specific test class
pytest tests/test_suite.py::TestAuth -v
pytest tests/test_suite.py::TestJobMatcher -v
pytest tests/test_suite.py::TestRecommendationEngine -v
pytest tests/test_suite.py::TestPerformance -v
```

**Test Coverage:**
- ✅ 98 tests passing · 4 skipped (optional AI API)
- ✅ Auth: registration, login, hashing, validation
- ✅ Resume: parsing, skill extraction, edge cases
- ✅ Job Matcher: skill/experience/education/overall scoring
- ✅ Recommendation Engine: ranking, tips, cover letters, tracking
- ✅ Job Search Preferences: save/load/history
- ✅ Edge Cases: empty inputs, Unicode, very long JDs
- ✅ Performance: 50-job ranking < 0.5s, full pipeline < 5s

---

## 🌐 API Keys

| Service | Variable | Where to Get |
|---------|----------|-------------|
| Google Gemini | `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com) — Free |
| LinkedIn (optional) | `LINKEDIN_EMAIL` / `LINKEDIN_PASSWORD` | Your LinkedIn account |

---

## 🔧 Environment Variables

```env
# Required
GEMINI_API_KEY=AIza...

# Database
DATABASE_PATH=data/database.db

# LinkedIn Scraping (optional — Guest API works without these)
LINKEDIN_EMAIL=your@email.com
LINKEDIN_PASSWORD=yourpassword
SCRAPER_HEADLESS=true

# App Config
LOG_LEVEL=INFO
SESSION_TIMEOUT_HOURS=24
MAX_RESUME_SIZE_MB=10
```

---

## 📊 Match Score Formula

```
Overall Match = (Skills × 50%) + (Experience × 25%) + (Education × 15%) + (Responsibilities × 10%)

Grade:  Excellent = 85–100  |  Good = 70–84  |  Fair = 60–69  |  Poor = 0–59
```

---

## 🚢 Deployment

| Platform | Guide |
|----------|-------|
| **Streamlit Cloud** | [deployment_guide.md#streamlit-cloud](deployment_guide.md) |
| **Render** | [deployment_guide.md#render](deployment_guide.md) |
| **Docker** | [deployment_guide.md#docker](deployment_guide.md) |

---

## 📜 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 👨‍💻 Author

Built with ❤️ using Streamlit + Google Gemini + LinkedIn Job Scraping

