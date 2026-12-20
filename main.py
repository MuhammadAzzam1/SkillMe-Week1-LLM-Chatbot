"""StudyBuddy: a subject-focused terminal study assistant using Groq."""

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from groq import (
    APIConnectionError,
    APIError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    PermissionDeniedError,
    RateLimitError,
)

from conversation import Conversation
from prompts import explain_concept, quiz_me, studybuddy_system_prompt

SUBJECTS = {
    "1": "Python",
    "2": "DBMS",
    "3": "Machine Learning",
    "4": "General",
}
MODEL = "openai/gpt-oss-20b"
SAVE_FILE = Path(__file__).with_name("conversation.json")
MAX_SAVE_BYTES = 1_000_000


def choose_subject(input_func=input, output_func=print) -> str:
    output_func("\nChoose a subject:")
    for number, subject in SUBJECTS.items():
        output_func(f"{number}. {subject}")

    while True:
        choice = input_func("Enter 1-4: ").strip()
        if choice in SUBJECTS:
            return SUBJECTS[choice]
        output_func("Please enter a number from 1 to 4.")


def ask_llm(client: Groq, messages: list[dict[str, str]]) -> str:
    """Send the complete retained conversation to Groq."""
    completion = client.chat.completions.create(model=MODEL, messages=messages)
    if not completion.choices:
        return ""
    answer = completion.choices[0].message.content
    return answer.strip() if answer else ""


def api_error_message(error: APIError) -> str:
    # Never print the exception: request details may contain credentials.
    if isinstance(error, AuthenticationError):
        return "Invalid Groq API key. Check GROQ_API_KEY in your .env file."
    if isinstance(error, PermissionDeniedError):
        return "Groq denied access. Check your account and model access."
    if isinstance(error, RateLimitError):
        return "Groq's rate limit was reached. Please try again later."
    if isinstance(error, APITimeoutError):
        return "The request timed out. Please try again."
    if isinstance(error, APIConnectionError):
        return "Could not connect to Groq. Check your internet connection."
    if isinstance(error, APIStatusError):
        return "Groq could not complete the request. Please try again later."
    return "The Groq request failed. Please try again."


def save_conversation(conversation: Conversation, subject: str, api_key: str, path: Path = SAVE_FILE) -> None:
    # Conversation data contains only the subject and message text, never env variables.
    if any(
        "gsk_" in message["content"].lower() or (api_key and api_key in message["content"])
        for message in conversation.messages
    ):
        raise ValueError("Conversation contains a possible API key and cannot be saved.")
    data = {"subject": subject, "messages": conversation.messages}
    encoded = (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if len(encoded) > MAX_SAVE_BYTES:
        raise ValueError("Conversation is too large to save.")
    path.write_bytes(encoded)


def load_conversation(path: Path = SAVE_FILE) -> tuple[str, Conversation]:
    if path.stat().st_size > MAX_SAVE_BYTES:
        raise ValueError("Saved conversation is too large.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"subject", "messages"}:
        raise ValueError("Saved conversation has an invalid format.")
    subject = data["subject"]
    if subject not in SUBJECTS.values():
        raise ValueError("Saved conversation has an invalid subject.")
    return subject, Conversation.from_messages(studybuddy_system_prompt(subject), data["messages"])


def prepare_question(text: str) -> str | None:
    if not text.startswith("/"):
        return text
    command, _, topic = text.partition(" ")
    topic = topic.strip()
    if command.lower() == "/explain":
        return explain_concept(topic) if topic else None
    if command.lower() == "/quiz":
        return quiz_me(topic) if topic else None
    return None


def chatbot(input_func=input, output_func=print) -> None:
    load_dotenv(Path(__file__).with_name(".env"))
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        output_func("GROQ_API_KEY is missing. Copy .env.example to .env and add your key.")
        return

    try:
        subject = choose_subject(input_func, output_func)
        conversation = Conversation(studybuddy_system_prompt(subject))
        output_func(f"\nSubject: {subject}")
        output_func('Ask a question, use /explain or /quiz, or enter "exit" or "quit".\n')
        try:
            client = Groq(api_key=api_key, timeout=30.0, max_retries=0)
        except Exception:
            output_func("Could not set up the Groq client. Check your installation.")
            return

        while True:
            text = input_func("You: ").strip()
            if text.lower() in {"exit", "quit"}:
                output_func("Goodbye.")
                return
            if not text:
                output_func("Please enter a question.")
                continue
            if text.lower() == "/save":
                try:
                    save_conversation(conversation, subject, api_key)
                    output_func("Conversation saved to conversation.json.")
                except (OSError, ValueError):
                    output_func("Could not save the conversation. Check the file location and content.")
                continue
            if text.lower() == "/load":
                try:
                    subject, conversation = load_conversation()
                    output_func(f"Conversation loaded. Subject: {subject}.")
                except FileNotFoundError:
                    output_func("No saved conversation found. Use /save first.")
                except (OSError, ValueError, UnicodeError):
                    output_func("Could not load the conversation. Check conversation.json.")
                continue
            prompt = prepare_question(text)
            if prompt is None:
                if text.lower() in {"/explain", "/quiz"}:
                    output_func("Add a topic after the command, for example: /explain Python lists")
                else:
                    output_func("Unknown command. Use /explain <topic>, /quiz <topic>, /save, or /load.")
                continue

            request_messages = conversation.messages_for(prompt)
            try:
                answer = ask_llm(client, request_messages)
            except APIError as error:
                output_func(api_error_message(error))
                continue
            except Exception:
                output_func("Could not complete the request. Please try again.")
                continue

            if not answer:
                output_func("Groq returned an empty response. Please try again.\n")
                continue
            conversation.add_message("user", prompt)
            conversation.add_message("assistant", answer)
            output_func(f"StudyBuddy: {answer}\n")
    except (KeyboardInterrupt, EOFError):
        output_func("\nGoodbye.")


if __name__ == "__main__":
    chatbot()
