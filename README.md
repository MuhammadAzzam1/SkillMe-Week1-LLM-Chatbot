# SkillMe Groq Terminal Chatbot

A small Python chatbot for SkillMe Generative AI Engineering — Week 1. Choose a subject, ask one question at a time, and get an answer from Groq in the VS Code terminal. Each question is sent independently; the chatbot does not save conversation history.

## Features

- Python, DBMS, Machine Learning, or General subject selection
- Subject-specific system instruction with each question
- Repeated questions until `exit` or `quit`
- Clear messages for missing keys, API errors, empty input, and empty responses

## Technologies

- Python 3
- Official Groq Python SDK (`groq`)
- `python-dotenv`
- `openai/gpt-oss-20b` ([model details](https://console.groq.com/docs/model/openai/gpt-oss-20b), [free-plan limits](https://console.groq.com/docs/rate-limits))

## Get an API key

Create a key in the [Groq console](https://console.groq.com/keys). Keep it private. Free-plan access and limits depend on your Groq account; check the limits shown in your console.

## Setup and run

Install Python 3 if needed. In the project folder, run these commands in the VS Code PowerShell terminal:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env` and replace the placeholder with your key:

```text
GROQ_API_KEY=your_api_key_here
```

Then start the chatbot:

```powershell
.\.venv\Scripts\python.exe main.py
```

The `.env` file is ignored by Git. Never commit it or show its key in screenshots, terminal output, or the demo video.

## Example interaction

```text
Choose a subject:
1. Python
2. DBMS
3. Machine Learning
4. General
Enter 1-4: 1

Subject: Python
Ask a question, or enter "exit" or "quit" to stop.

You: What is a Python list?
Groq: A Python list is an ordered, mutable collection of items.

You: quit
Goodbye.
```

## Internship context

SkillMe Generative AI Engineering — Week 1: make a real LLM API call from Python and build a simple terminal chatbot that answers one question at a time.
