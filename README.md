# Healthify — AI-Powered Health & Diet Platform

<img width="1376" height="768" alt="Healthify" src="https://github.com/user-attachments/assets/595c241f-63b5-476a-a4f3-df2a76b6d788" />

A full-stack health and wellness platform that combines a **RAG-powered medical chatbot**, **agentic function-calling AI**, **food & calorie tracking**, and **live AI-generated dietary recommendations** — all in a modern dark-glass UI.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Features](#features)
- [Agentic Architecture](#agentic-architecture)
- [Project Structure](#project-structure)
- [API Reference](#api-reference)
- [Setup Instructions](#setup-instructions)
- [Environment Variables](#environment-variables)
- [Technologies Used](#technologies-used)
- [Contributing](#contributing)

---

## Project Overview

Healthify is split into two main modules:

| Module | Description |
|--------|-------------|
| **`AI_Medical_Chatbot/`** | Standalone RAG chatbot — ingests a medical PDF knowledge base, embeds it into Pinecone, and answers general health queries via Groq LLM |
| **`healthcare_diet_app/`** | Full-stack diet tracking app — Django REST API backend + Next.js 15 frontend, with an **agentic chatbot** that reads the user's own food & symptom logs |

---

## Features

### 🤖 Agentic AI Chatbot
- **Personal questions** (`"What did I eat yesterday?"`, `"Is my diet causing my headache?"`) → AI autonomously calls database tools and answers with **your real data**
- **General health questions** → routed to the RAG medical knowledge base (Pinecone + Groq)
- **`🔧 Used your data`** badge appears when the AI read your database to answer
- Inline Markdown rendering (bold, italic, bullet lists) in chat bubbles
- Groq `llama-3.3-70b-versatile` model with native tool-calling API

### 📊 Live AI Recommendations Tab
- Fetches last 7 days of food logs + 14 days of symptoms from the database
- Sends data to Groq for analysis — returns structured JSON insights
- Displays: **Summary banner**, colour-coded **Insights** (warning / info / success / critical), **Foods to Avoid**, **Eat More**, and **Next Steps**
- `✨ AI-Powered` badge (Groq responded) or `📋 Basic Analysis` (rule-based fallback)
- Auto-refreshes when you log food; manual refresh button

### 🍽️ Food Logging
- Log meals (Breakfast / Lunch / Dinner / Snack) with food name and quantity
- Coloured meal-type badges with emoji icons
- Edit & delete via portal modals that always open at screen top
- Date defaults to today (local date)

### 📈 Calorie Tracking
- Look up calories for any food via built-in calorie database (CSV-powered)
- Daily calorie total shown in the Recommendations strip
- Calorie advice automatically adjusts (low / healthy / high)

### 🩺 Symptom Logging
- Log symptoms with severity (1–10), free-text notes, and optional food link
- Quick-pick chips for common symptoms
- Datalist autocomplete on the symptom input
- Portal modals with coloured food-log dropdown

### 📋 History Log
- View, edit, and delete all food and symptom entries
- Smooth scroll-to-top + body-scroll lock when editing
- Portal modals with animated slide-in-down

### 🏠 Dashboard
- Today's food count at a glance
- Quick navigation to all tabs

---

## Agentic Architecture

The chatbot uses **Approach C: Groq Native Tool Calling** — the LLM autonomously decides which database tools to call based on the user's question.

```mermaid
flowchart TD
    U([User Question]) --> DETECT{Personal or General?}
    DETECT -- General --> RAG["RAG Medical Chain\nPinecone + Groq\n(medical_chatbot_api.py)"]
    DETECT -- Personal --> TOOLS["Groq Tool-Calling LLM\nllama-3.3-70b-versatile\n(agentic_chatbot.py)"]

    TOOLS -- "invokes tool" --> TF["fetch_user_food_logs\n(days, meal filter)"]
    TOOLS -- "invokes tool" --> TS["fetch_user_symptoms\n(days, severity filter)"]
    TOOLS -- "invokes tool" --> TFR["fetch_food_symptom_relations\n(correlation analysis)"]
    TOOLS -- "invokes tool" --> TNS["fetch_nutritional_summary\n(meal type aggregation)"]

    TF --> DB[("Django ORM\nFoodLog + SymptomLog")]
    TS --> DB
    TFR --> DB
    TNS --> DB

    DB -- "tool results" --> TOOLS
    TOOLS --> RESP["Personalised Answer\n+ tools_used list"]
    RAG --> RESP2["Medical Reference Answer"]

    style TOOLS fill:#3730a3,color:#e0e7ff
    style RAG fill:#065f46,color:#d1fae5
    style DB fill:#1e1b4b,color:#c7d2fe
    style RESP fill:#1f2937,color:#f9fafb
    style RESP2 fill:#1f2937,color:#f9fafb
```

### How Personal Detection Works

The module `agentic_chatbot.py` runs a fast regex scan for 25+ personal trigger patterns before making any API call:

```
"my", "I", "did I", "what did I eat", "I ate", "I feel",
"yesterday", "last week", "my diet", "my symptoms", "my meal",
"my breakfast / lunch / dinner", "causing my", "should I avoid",
"what should I eat", "my intake", "am I eating", "my calorie" …
```

- **Match found** → agentic loop (up to 5 iterations, model calls tools, gets results, produces final answer)
- **No match** → existing RAG chain, unchanged

### Recommendations Flow

```mermaid
flowchart LR
    FE["Frontend\nrecommendations.tsx"] -- "POST /api/recommendations/" --> VIEW["Django View\nget_ai_recommendations"]
    VIEW -- "last 7 days" --> FL[("FoodLog ORM")]
    VIEW -- "last 14 days" --> SL[("SymptomLog ORM")]
    VIEW -- "structured data" --> GEN["generate_ai_recommendations()\nGroq llama-3.3-70b-versatile"]
    GEN -- "strict JSON" --> PARSE["JSON parser\n+ fallback rule engine"]
    PARSE --> RES["{ insights, foods_to_avoid,\nfoods_to_eat_more, next_steps,\nsummary, generated_by }"]
    RES --> FE

    style GEN fill:#3730a3,color:#e0e7ff
    style FE fill:#065f46,color:#d1fae5
```

---

## Project Structure

```
HealthCare/
│
├── AI_Medical_Chatbot/              # Standalone RAG chatbot module
│   ├── Data/                        # Medical PDF knowledge base
│   ├── src/                         # Embedding + retrieval logic
│   ├── research/                    # Jupyter notebooks / experiments
│   ├── requirements.txt
│   └── setup.py
│
└── healthcare_diet_app/
    ├── backend/                     # Django REST API
    │   └── healthapp/
    │       ├── models.py            # FoodLog, SymptomLog models
    │       ├── serializers.py       # DRF serializers
    │       ├── views.py             # All API views
    │       ├── urls.py              # URL routing
    │       ├── agentic_chatbot.py   # ✨ Groq tool-calling engine
    │       ├── medical_chatbot_api.py   # RAG chain (Pinecone + Groq)
    │       └── medical_chatbot_gemini.py # Gemini fallback
    │
    └── frontend/healthify/          # Next.js 15 app
        └── src/app/
            ├── components/
            │   ├── chatbot.tsx        # Agentic chatbot UI
            │   ├── recommendations.tsx # AI recommendations tab
            │   ├── food_log.tsx       # Meal logging form
            │   ├── history_log.tsx    # Log history + edit/delete
            │   ├── symptoms_log.tsx   # Symptom logging form
            │   ├── calories_tab.tsx   # Daily calorie tracker
            │   ├── calorie_lookup.tsx # Food calorie lookup
            │   ├── Log.tsx            # Tab container
            │   ├── DashBoard.tsx      # Dashboard overview
            │   ├── About.tsx          # About page
            │   ├── header.tsx
            │   ├── footer.tsx
            │   └── health_links.tsx
            └── globals.css            # Global styles + animations
```

---

## API Reference

### Food Logs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/foodlogs/` | List all food logs (filterable by `?date=YYYY-MM-DD`) |
| `POST` | `/api/foodlogs/` | Create a new food log entry |
| `GET` | `/api/foodlogs/<id>/` | Retrieve a single entry |
| `PUT/PATCH` | `/api/foodlogs/<id>/` | Update a food log |
| `DELETE` | `/api/foodlogs/<id>/` | Delete a food log |

### Symptom Logs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/symptoms/` | List all symptom logs |
| `POST` | `/api/symptoms/` | Log a new symptom |
| `GET` | `/api/symptoms/<id>/` | Retrieve a single entry |
| `PUT/PATCH` | `/api/symptoms/<id>/` | Update a symptom log |
| `DELETE` | `/api/symptoms/<id>/` | Delete a symptom log |

### Chatbot

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/chatbot/status/` | Check API key + Pinecone connectivity |
| `POST` | `/api/chatbot/` | RAG medical chatbot (general questions) |
| `POST` | `/api/chatbot/agentic/` | ✨ Agentic chatbot — routes personal vs. general automatically |

**Agentic chatbot request / response:**
```json
// Request
{ "question": "Is what I ate yesterday causing my headache?" }

// Response
{
  "answer": "Based on your logs, you had ...",
  "tools_used": ["fetch_user_food_logs", "fetch_user_symptoms"],
  "is_personal": true,
  "data_summary": { ... },
  "status": "success"
}
```

### Recommendations

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/recommendations/` | ✨ Generate live AI recommendations from user's data |

**Response:**
```json
{
  "insights": [
    { "type": "food-symptom-link", "severity": "warning", "title": "...", "detail": "..." }
  ],
  "foods_to_avoid": ["Spicy food", "Caffeine"],
  "foods_to_eat_more": ["Leafy greens", "Whole grains"],
  "next_steps": ["Log breakfast daily", "Drink 8 glasses of water"],
  "summary": "One-sentence overall assessment.",
  "generated_by": "ai",
  "status": "success"
}
```

> Insight `severity` values: `warning` · `info` · `success` · `critical`  
> Insight `type` values: `food-symptom-link` · `nutrition` · `pattern` · `hydration` · `lifestyle`

---

## Setup Instructions

### Prerequisites
- Python 3.10+
- Node.js 18+
- A [Groq API key](https://console.groq.com/) (free tier works)
- A [Pinecone](https://www.pinecone.io/) account + index named `medicalbot`

---

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/HealthCare.git
cd HealthCare
```

---

### 2. AI Medical Chatbot Setup *(one-time — builds the vector index)*

```bash
cd AI_Medical_Chatbot
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
# Place your medical PDF in Data/ then run the ingestion script
python src/ingest.py
```

---

### 3. Backend Setup

```bash
cd healthcare_diet_app/backend
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
# Or manually:
pip install django djangorestframework groq pinecone-client langchain-huggingface python-dotenv

# Copy and fill in your environment variables
cp .env.example .env           # see Environment Variables section

python manage.py migrate
python manage.py runserver
```

Backend will be available at **`http://127.0.0.1:8000`**

---

### 4. Frontend Setup

```bash
cd healthcare_diet_app/frontend/healthify
npm install
npm run dev
```

Frontend will be available at **`http://localhost:3000`**

---

## Environment Variables

Create a `.env` file in `healthcare_diet_app/backend/` (never commit this file):

```env
# Groq — powers both the agentic chatbot and the RAG chain
GROQ_API_KEY=your_groq_api_key_here

# Pinecone — stores medical knowledge base embeddings
PINECONE_API_KEY=your_pinecone_api_key_here
PINECONE_INDEX_NAME=medicalbot

# Django
SECRET_KEY=your_django_secret_key_here
DEBUG=True
```

---

## Technologies Used

### Backend
| Technology | Purpose |
|------------|---------|
| **Django 4.2** | Web framework |
| **Django REST Framework** | REST API |
| **Groq SDK** | LLM inference (tool calling + RAG) |
| **`llama-3.3-70b-versatile`** | Agentic chatbot + recommendations |
| **`qwen/qwen3.8-27b`** | RAG medical chatbot fallback |
| **Pinecone** | Vector database for medical knowledge |
| **LangChain + HuggingFace** | Embedding pipeline for RAG |
| **python-dotenv** | Environment variable management |

### Frontend
| Technology | Purpose |
|------------|---------|
| **Next.js 15** | React framework with App Router |
| **TypeScript** | Type-safe components |
| **Axios** | HTTP client |
| **Ant Design Icons** | UI icon library |
| **PapaParse** | CSV parsing for calorie lookup |
| **React Portals** | Modal rendering outside DOM hierarchy |

---

## Contributing

Contributions are welcome! Please open issues or pull requests.

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Commit your changes: `git commit -am 'Add new feature'`
4. Push to the branch: `git push origin feature/your-feature`
5. Open a pull request
