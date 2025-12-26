# Product Sales & Support Docs Assistant (Doc-Grounded Q&A + Demo Requests + “Docs Gap” Alerts)

A lightweight, doc-grounded chat assistant for pre-sales and support. It answers questions **only from your product documentation** (a single PDF + optional summary text). If a question can’t be answered from the docs, it triggers a **Pushover notification** to capture “docs gaps” and prioritize documentation updates. It also supports **opt-in lead capture** for demo/pricing/support follow-ups via OpenAI tool calling.

---

## Features

- **Doc-grounded answers only**  
  Responds using *only* the provided PDF guide/FAQ + summary to reduce hallucinations and keep answers consistent.
- **Docs-gap detection → push alerts**  
  When a question isn’t answerable from the docs, the assistant calls `record_docs_gap(...)`, which sends a **Pushover push notification**.
- **Opt-in lead capture for demo/pricing/support**  
  When the user requests a demo, pricing, or support follow-up, the assistant asks for an email and calls `record_lead(...)` *only if the user provides an email*.
- **No embeddings / no vector DB**  
  This project intentionally avoids RAG/embeddings for simplicity. It loads the PDF text into the system prompt.

---

## Tech Stack

- **Python**
- **Gradio** (web chat UI)
- **OpenAI** Chat Completions + tool calling
- **pypdf** (PDF text extraction)
- **Pushover** (push notifications)
- **python-dotenv** (env var management)
- **uv** (dependency + environment management)

---

## Project Structure

```text
product-chat-assistant/
  src/
    product_chat_assistant.py
  data/
    product_guide_faq.pdf
    summary.txt
  .env.example
  pyproject.toml
  uv.lock
  README.md
```

# Setup
## 1) Install uv

If you don't already have uv:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```


Restart your terminal (or open a new one) so uv is on your PATH.

## 2) Install dependencies

From the repo root:

```bash
uv sync
```

## 3) Configure environment variables

Copy the template and fill in your values:

```bash
cp .env.example .env
```


Example .env:

```bash
OPENAI_API_KEY=your_openai_api_key_here

# Pushover notifications
PUSHOVER_TOKEN=your_pushover_app_token_here
PUSHOVER_USER=your_pushover_user_key_here

# Product + docs
PRODUCT_NAME=SignalWeave Analytics Fabric
DOCS_PDF_PATH=data/product_guide_faq.pdf
DOCS_SUMMARY_PATH=data/summary.txt
```

# Pushover Setup
## 1) Create your Pushover account and install the app

Install the Pushover app (iOS/Android/Desktop) and create an account.

## 2) Get your User Key

From your Pushover dashboard, copy Your User Key and set it as:

```bash
PUSHOVER_USER
```

## 3) Create an Application/API Token

Create a New Application/API Token, then copy the API Token/Key and set it as:

```bash
PUSHOVER_TOKEN
```

#Run the App
## 1) Start the Gradio app

From the repo root:
```bash
uv run python src/product_chat_assistant.py
```


You’ll see a local URL like:
```bash
Running on local URL:  http://127.0.0.1:7860
```


Open it in your browser.

## 2) Stop the app
```bash
Press Ctrl + C in the terminal.
```

# How It Works
## 1) Document loading

On startup, the app loads:


<span style="color: grey;">DOCS_PDF_PATH </span>→ extracts all text from the PDF using <span style="color: grey;">pypdf</span>

<span style="color: grey;">DOCS_SUMMARY_PATH</span> → loads an optional summary text file

Both are injected into the system prompt.

## 2) Assistant policy

The assistant follows strict rules:

Answer only using the provided documentation

If not answerable → call <span style="color: grey;">record_docs_gap(question=..., notes=...)</span> (push alert)

For demo/pricing/support follow-ups → ask for email (opt-in) → call <span style="color: grey;">record_lead(...)</span> only after email is provided

# Try These Prompts

## 1) Doc-grounded Q&A

* “What integrations do you support?”

* “How do you enforce schemas?”

* “What are your plan limits and retention options?”


## 2) Demo / pricing lead capture

* “Can I get a demo? We need Snowflake + Looker.”

* “We track ~300M events/month. What pricing tier fits?”

* “Can someone contact me about enterprise support?”

## 3) Docs-gap trigger

* “Do you have a Terraform provider?”

* “Do you support Airflow?”

* “Can you sign a HIPAA BAA?”

When the docs don’t include the answer, you should receive a Pushover notification tagged [DOCS GAP].