"""A small subject-focused terminal chatbot using Groq."""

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

SUBJECTS = {
    "1": "Python",
    "2": "DBMS",
    "3": "Machine Learning",
    "4": "General",
}
MODEL = "openai/gpt-oss-20b"


def choose_subject(input_func=input, output_func=print) -> str:
    output_func("\nChoose a subject:")
    for number, subject in SUBJECTS.items():
        output_func(f"{number}. {subject}")

    while True:
        choice = input_func("Enter 1-4: ").strip()
        if choice in SUBJECTS:
            return SUBJECTS[choice]
        output_func("Please enter a number from 1 to 4.")


def system_instruction(subject: str) -> str:
    if subject == "General":
        return "You are a helpful assistant. Answer clearly and concisely."
    return (
        f"You are a helpful {subject} tutor. Answer clearly and concisely. "
        f"Stay on the subject of {subject}; ask for clarification when needed."
    )


def ask_groq(client: Groq, subject: str, question: str) -> str:
    completion = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_instruction(subject)},
            {"role": "user", "content": question},
        ],
    )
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


def chatbot(input_func=input, output_func=print) -> None:
    load_dotenv(Path(__file__).with_name(".env"))
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        output_func("GROQ_API_KEY is missing. Copy .env.example to .env and add your key.")
        return

    try:
        subject = choose_subject(input_func, output_func)
        output_func(f"\nSubject: {subject}")
        output_func('Ask a question, or enter "exit" or "quit" to stop.\n')
        try:
            client = Groq(api_key=api_key, timeout=30.0, max_retries=0)
        except Exception:
            output_func("Could not set up the Groq client. Check your installation.")
            return

        while True:
            question = input_func("You: ").strip()
            if question.lower() in {"exit", "quit"}:
                output_func("Goodbye.")
                return
            if not question:
                output_func("Please enter a question.")
                continue

            try:
                answer = ask_groq(client, subject, question)
            except APIError as error:
                output_func(api_error_message(error))
                continue
            except Exception:
                output_func("Could not complete the request. Please try again.")
                continue

            if answer:
                output_func(f"Groq: {answer}\n")
            else:
                output_func("Groq returned an empty response. Please try again.\n")
    except (KeyboardInterrupt, EOFError):
        output_func("\nGoodbye.")


if __name__ == "__main__":
    chatbot()
