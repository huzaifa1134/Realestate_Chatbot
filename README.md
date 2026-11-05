# CoreGPT — Real Estate Chatbot

A multilingual real estate assistant. Users pick a language, describe what they want in plain text (for example, "3 bedroom villa in Dubai under 2 million"), and the bot searches a property database and replies with matching listings. It is a FastAPI microservice with a Streamlit chat front end, powered by Google Gemini.

## Features

- **Multilingual** — English, Roman Urdu, Arabic, and French.
- **Natural-language property search** — extracts city, bedrooms, property type, and price range from free text, then queries MySQL.
- **Quick filters** — property-type buttons for fast browsing.
- **Conversation memory** — chat history is stored in MySQL per user and can be cleared.
- **Production concerns** — rate limiting (SlowAPI), request logging with timing, restricted CORS, and structured logging to console and file.
- **Interactive docs** — Swagger UI at `/docs`, ReDoc at `/redoc`.

## Tech Stack

Python 3.11 · FastAPI · Google Gemini · MySQL · Streamlit · SlowAPI · Pydantic

## Project Structure

```
├── main.py                          # FastAPI app, middleware, logging
├── ui.py                            # Streamlit chat UI
├── app/
│   ├── api/endpoints.py             # Route handlers
│   ├── models/schemas.py            # Pydantic request/response models
│   └── services/
│       ├── llm_service.py           # Gemini integration
│       ├── conversation_manager.py  # Conversation history (MySQL)
│       └── db_service.py            # Query extraction and property search
└── testfile.py
```

## Getting Started

```bash
git clone https://github.com/huzaifa1134/Realestate_Chatbot.git
cd Realestate_Chatbot

python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file:

```env
GEMINI_API_KEY=your_gemini_api_key
DB_HOST=localhost
DB_PORT=3306
DB_USER=your_user
DB_PASSWORD=your_password
DB_NAME=your_database
```

The service expects a MySQL `properties` table with the columns `Property_Name`, `Type`, `City`, `Bedrooms`, `Area_sqft`, and `Price_USD`. The conversation history table is created automatically.

```bash
# Back end
uvicorn main:app --reload --port 8000

# Front end (set API_BASE_URL in ui.py to http://localhost:8000 for local use)
streamlit run ui.py
```

## API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/welcome` | Welcome message and language options |
| POST | `/select-language` | Save the language and get a localized greeting |
| POST | `/quick-filter` | Search by property type |
| POST | `/chat` | Send a message and get a reply with matching properties |
| DELETE | `/clear-history/{user_id}` | Clear a user's conversation history |

## Author

**Huzaifa Jawed** — [GitHub](https://github.com/huzaifa1134) · [LinkedIn](https://www.linkedin.com/in/huzaifa-jawed-030ab7275/)
