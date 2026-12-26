# MedExplain

**GenAI-Based Medical Report Understanding, Health History & Medicine Reminder System**

> **Important Safety & Educational Disclaimer:**  
> MedExplain is strictly an **educational and personal organization tool**, NOT a diagnostic tool. It **never** diagnoses diseases, prescribes medications, or recommends changing dosages or stopping treatments. All medicine schedules and reminders must be entered or confirmed by the user based on their doctor's prescription.

---

## Architecture & Modules

| Module | Description |
| --- | --- |
| **Entry Flow (Auth)** | Landing screen with **Login** & **Sign Up**, JWT auth, bcrypt hashing, preferred language (`en`/`te`), protected routes. |
| **1. Upload & OCR** | Drag-and-drop PDF/JPG/PNG ingestion via Gemini `gemini-2.5-flash` multimodal OCR with PyMuPDF / pdfplumber / Tesseract fallback. |
| **2. Parameter Analysis** | Compares numeric values against printed reference ranges with color-coded badges (`Low`, `Normal`, `High`, `Unclear/Review`), visual range bars, sort/filter, and manual edit/verify controls. |
| **3. GenAI Explanation** | Simple (analogy-driven) & Detailed explanations in English and Telugu (`తెలుగు`). |
| **4. RAG Chatbot** | Report-scoped multi-turn chatbot backed by **SQLite** + **ChromaDB** (auto-seeded with MedlinePlus/NIH/WHO content) with clear source citations and strict safety refusals. |
| **5. Multilingual & Voice** | Global `English` / `తెలుగు` switcher with `Noto Sans Telugu`, browser Speech-to-Text (`en-IN` / `te-IN`), and Text-to-Speech Read Aloud. |
| **6. Trend Comparison** | Select 2+ reports across dates, compare matching markers with **Recharts** line charts & reference bands, flag unit/lab/range changes, generate AI trend summaries. |
| **7. PDF Export** | Download patient-friendly ReportLab PDF summaries in **English**, **Telugu**, or **Bilingual** format. |
| **8. Health History** | Chronological history of all uploads, voice-enabled search/filter, reopen reports & chats, strict per-user scoping, permanent deletion. |
| **9. My Medicine** | Manual & prescription-draft schedules (Daily / Weekly Once / Custom Days), live reminder engine (toast + chime + browser Notification + EN/TE voice announcement), Daily Dose Tracker (`Taken` / `Skipped` / `Snooze 15m`), weekly adherence chart. |

---

## Project Structure

```text
MedExplainproject/
├── .env.example
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── database.py
│       ├── models.py
│       ├── schemas.py
│       ├── auth.py
│       ├── routers/        # auth, dashboard, reports, chat, compare, medicines
│       └── services/       # gemini, ocr, analysis, knowledge_base, rag, safety, pdf, demo
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── api/client.js
        ├── i18n/translations.js
        ├── contexts/       # Auth, Language, Reminder
        ├── hooks/useSpeech.js
        ├── components/     # Layout, DisclaimerBanner, StatusBadge, VoiceButton, ReminderToast
        └── pages/          # Auth, Dashboard, Upload, ReportDetail, History, Compare, Medicine, AskAI, Profile
```

---

## Quick Start

### 1. Environment Configuration
Copy `backend/.env.example` to `backend/.env` and add your free-tier Groq API key (from https://console.groq.com/keys):
```bash
GROQ_API_KEY=gsk_your_groq_api_key_here
GROQ_TEXT_MODEL=openai/gpt-oss-120b
GROQ_VISION_MODEL=meta-llama/llama-4-scout-17b-16e-instruct
```
> If `GROQ_API_KEY` is left blank, MedExplain automatically runs in a **clean Educational Fallback / Mock Mode** powered by the pre-seeded ChromaDB knowledge base (MedlinePlus / WHO / NIH) and local PDF/OCR parsers.

### 2. Backend (FastAPI + SQLite + ChromaDB)
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
- API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`
- SQLite DB and ChromaDB vector store auto-create and auto-seed on startup under `backend/data/`.

### 3. Frontend (React + Vite + Tailwind)
```powershell
cd frontend
npm install
npm run dev
```
- App URL: `http://localhost:5173`
- Proxies `/api` requests automatically to `http://127.0.0.1:8000`.

### 4. Instant Demo Data
1. Register or log in on the landing screen.
2. Click **Load Demo Data** on the Dashboard to seed:
   - 2 sample lab reports (**CBC & Lipid Profile** across two different dates and labs, highlighting a lab/range change)
   - 1 sample Diabetes medicine schedule (**Metformin 500mg**) ready for the live reminder engine & adherence tracker.

---

## Telugu PDF Export Note
On Windows, MedExplain automatically detects `C:\Windows\Fonts\Nirmala.ttf` for Telugu Unicode rendering in PDF exports. On Linux/macOS servers, place `NotoSansTelugu-Regular.ttf` in `backend/app/assets/` for Telugu glyph support.
