# StudyBuddy ? SkillMe AI Study Assistant

StudyBuddy is a small terminal chatbot for the SkillMe Generative AI Engineering internship. In Week 1, it answered independent questions with Groq. Week 2 adds conversation memory, study commands, and local save/load while keeping the original subject selection and error handling.

## Features

- Choose Python, DBMS, Machine Learning, or General at startup
- Ask normal questions and follow-ups using the retained conversation
- `/explain <topic>` for a definition, explanation, example, and summary
- `/quiz <topic>` for five numbered questions without immediate answers
- `/save` and `/load` for one local conversation file (`conversation.json`)
- `exit` or `quit` to stop; helpful messages for missing input and API errors

StudyBuddy sends the system instruction and recent messages with every question. It keeps at most 10 non-system messages (five completed exchanges) and removes the oldest completed exchange as needed. Saving writes only the subject and messages. Loading restores the saved subject and validates the message structure. The conversation file is local and ignored by Git; do not put secrets or personal information in chat messages you plan to save.

## Technologies

- Python 3
- Official Groq Python SDK (`groq`)
- `python-dotenv`
- `openai/gpt-oss-20b` ([model details](https://console.groq.com/docs/model/openai/gpt-oss-20b), [free-plan limits](https://console.groq.com/docs/rate-limits))

## Get an API key

Create a key in the [Groq console](https://console.groq.com/keys). Keep it private. Free-plan access and limits depend on your account.

## Setup and run

In the project folder, use the VS Code PowerShell terminal:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Put your key in `.env` as `GROQ_API_KEY=your_api_key_here`, replacing the placeholder. If you already configured `.env` in Week 1, keep your existing file. Run:

```powershell
.\.venv\Scripts\python.exe main.py
```

Run the local behavior checks with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Example interaction

```text
Choose a subject:
1. Python
2. DBMS
3. Machine Learning
4. General
Enter 1-4: 1

Subject: Python
Ask a question, use /explain or /quiz, or enter "exit" or "quit".

You: /explain Python decorators
StudyBuddy: [definition, explanation, example, and short summary]

You: Can you explain that more simply?
StudyBuddy: [simpler explanation using the earlier context]

You: /quiz Python decorators
StudyBuddy: [five numbered questions, without answers]

You: /save
Conversation saved to conversation.json.
You: quit
Goodbye.
```

Use `/load` after starting the program again to restore that saved conversation and subject. If no save exists or its JSON is invalid, StudyBuddy shows a message and continues with the current conversation.

`.env`, `conversation.json`, virtual environments, and Python cache files are ignored by Git. Do not show your API key or saved private conversations in a commit, screenshot, or demo video.

## Internship context

SkillMe Generative AI Engineering ? Week 1: make a real LLM API call from Python and build a simple terminal chatbot. Week 2: add a consistent StudyBuddy prompt, bounded conversation memory, prompt templates, and local save/load.
