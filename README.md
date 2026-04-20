# SinYa AI — Windows AI Assistant (Korean-First)

> A fully autonomous AI assistant that controls Windows, processes natural language in Korean, and integrates multiple LLMs with a cost-optimizing harness.

---

## Overview

**SinYa** (신야) is a personal AI assistant built for Windows 11, designed to understand casual Korean speech and execute real computer tasks — file management, web research, Excel automation, calendar sync, and more.

The project explores what a truly integrated "Jarvis-like" assistant looks like when every component is purpose-built: a multi-LLM routing harness, a cost ledger, an MCP tool layer, and a self-updating plugin system — all in ~9,000 lines of Python.

---

## Core Features

| Feature | Description |
|---------|-------------|
| **Multi-LLM Harness** | Routes tasks to Groq / Gemini / Claude / GPT-4o based on complexity and cost |
| **Korean NLU** | Handles slang, abbreviations, and informal speech via `NLUEngine` |
| **Computer Use** | Screenshots the screen, feeds to vision model, clicks/types autonomously |
| **Voice I/O** | Hotword detection ("시니야") → speech-to-text → Edge TTS reply |
| **MCP Tool Layer** | Direct tool dispatch (file, email, calendar, browser) without LLM token cost |
| **RAG Engine** | ChromaDB vector search over personal notes and documents |
| **Excel Automation** | Create, edit, and chart Excel files via natural language |
| **Obsidian Integration** | CRUD on personal knowledge vault |
| **Telegram Remote** | Full assistant control from mobile via Telegram bot |
| **Plugin System** | Hot-loadable plugins with self-update capability |
| **Cost Ledger** | Per-call token and cost tracking across all LLM providers |

---

## Architecture

```
User Input (text / voice / Telegram)
        │
        ▼
┌─────────────────────────────┐
│       SafetyFilter          │  blocks dangerous commands
└────────────┬────────────────┘
             │
             ▼
┌─────────────────────────────┐
│      MCP Preflight          │  handles music/file/email/calendar
│   (zero LLM token cost)     │  without calling any LLM
└────────────┬────────────────┘
             │ (if not handled)
             ▼
┌─────────────────────────────┐
│     AgentLoop._classify()   │  intent detection via Groq (free)
└────────────┬────────────────┘
             │
             ▼
┌─────────────────────────────┐
│      Model Router           │
│  light  → Groq  (free)      │
│  medium → Gemini (cheap)    │
│  heavy  → Claude (quality)  │
└────────────┬────────────────┘
             │
             ▼
┌─────────────────────────────┐
│   ContextCompressor         │  trims history to fit token budget
└────────────┬────────────────┘
             │
             ▼
┌─────────────────────────────┐
│   UnifiedLLM.get_reply()    │  LLM call with constitution injected
└────────────┬────────────────┘
             │
             ▼
┌─────────────────────────────┐
│   OutputChecker + Recovery  │  auto-retry up to 3× on failure
└────────────┬────────────────┘
             │
             ▼
┌─────────────────────────────┐
│   feedback_harness()        │  logs, learns, tracks cost
└─────────────────────────────┘
```

### Token Optimization Strategy

- **MCP Direct Intents** (`music`, `news`, `file`, `email`, `calendar`) bypass LLM entirely → 100% token savings on routine tasks
- **Model tiering**: classification uses free Groq; only complex tasks hit Claude
- **Context compression**: sliding window with semantic summarization keeps prompts lean
- **Prompt caching**: repeated system prompts (constitution) are cached at the API level

---

## Tech Stack

### Core
- **Python 3.10+** — monolithic `app.py` (~9,000 lines) + modular support files
- **Tkinter** — desktop GUI
- **asyncio** — async MCP communication

### LLM Providers
- `anthropic` — Claude Sonnet 4.6 (analysis, code)
- `google-genai` — Gemini 2.0 Flash (translation, summarization)
- `groq` — LLaMA 3.3 70B (classification, quick replies — free tier)
- `openai` — GPT-4o (optional fallback)

### MCP Servers (Node.js)
- `@playwright/mcp` — browser automation
- `tavily-mcp` — AI-powered web search
- `@modelcontextprotocol/server-filesystem` — file operations
- `@modelcontextprotocol/server-gmail` — email
- `@modelcontextprotocol/server-gcal` — Google Calendar

### Data & Storage
- `chromadb` + `sentence-transformers` — vector RAG
- `pdfplumber` — PDF extraction
- `openpyxl` — Excel
- `watchdog` — file system monitoring

### I/O
- `edge-tts` — Korean TTS
- `sounddevice` + `whisper` — speech recognition
- `openwakeword` — hotword detection
- `pyTelegramBotAPI` — Telegram remote control
- `pyautogui` — screen automation

---

## Project Structure

```
My AI/
├── app.py                  # Main monolith (~9,000 lines)
├── SINYA.md                # LLM constitution (injected into every call)
├── sinya_harness.py        # Harness engine — model routing, retry, cost
├── sinya_mcp_client.py     # MCP client for 5 Node.js servers
├── sinya_tools.py          # Tavily / Firecrawl / Portkey integrations
├── sinya_token_optimizer.py
├── core/                   # Config, EventBus, DI container, logger
├── features/               # Research, ComputerUse, Voice, Email, Calendar
├── data/                   # PDF, file processing, caching, learning
├── ui/                     # Tkinter window components
└── tests/                  # Classifier, harness, MCP tests
```

---

## Current Status

- **Actively developed** — daily use on Windows 11
- Core pipeline (harness → classify → route → reply) is stable
- MCP tool layer handles ~60% of requests without LLM calls
- Voice mode, Telegram remote, and Computer Use are functional
- Plugin system supports hot-loading of new capabilities

---

## Running Locally

```bash
# 1. Install dependencies
pip install anthropic google-genai groq pyTelegramBotAPI pdfplumber \
            openpyxl pyautogui sounddevice edge-tts feedparser yfinance \
            watchdog sentence-transformers chromadb

# 2. Configure API keys
cp sinya_config.example.json sinya_config.json
# Edit sinya_config.json with your keys

# 3. Run
python app.py
```

> **Note:** `sinya_config.json` is not included in this repo (contains API keys). You'll need keys for Groq (free), Gemini, and optionally Claude / Telegram.

---

## License

MIT
