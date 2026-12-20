"""Behavior checks for StudyBuddy without spending API quota."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from groq import APIConnectionError, AuthenticationError, RateLimitError

import main
from conversation import Conversation
from prompts import explain_concept, quiz_me, studybuddy_system_prompt


def completion(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


class ConversationTests(unittest.TestCase):
    def test_system_prompt_and_message_shape(self):
        prompt = studybuddy_system_prompt("DBMS")
        conversation = Conversation(prompt)
        self.assertEqual(conversation.messages, [{"role": "system", "content": prompt}])
        self.assertIn("unsure", prompt)
        self.assertIn("DBMS", prompt)
        conversation.add_message("user", "What is a key?")
        conversation.add_message("assistant", "A database identifier.")
        self.assertEqual([m["role"] for m in conversation.messages], ["system", "user", "assistant"])

    def test_no_duplicate_system_or_invalid_order(self):
        conversation = Conversation("Study prompt")
        with self.assertRaises(ValueError):
            conversation.add_message("system", "Another prompt")
        with self.assertRaises(ValueError):
            conversation.add_message("assistant", "Too early")
        conversation.add_message("user", "Question")
        with self.assertRaises(ValueError):
            conversation.add_message("user", "Another question")

    def test_request_keeps_context_without_committing_question(self):
        conversation = Conversation("Study prompt")
        conversation.add_message("user", "What is a decorator?")
        conversation.add_message("assistant", "It wraps a function.")
        request = conversation.messages_for("Can you explain that simply?")
        self.assertEqual(len(request), 4)
        self.assertEqual(request[-1], {"role": "user", "content": "Can you explain that simply?"})
        self.assertEqual(len(conversation.messages), 3)

    def test_twenty_turns_stay_bounded_and_ordered(self):
        conversation = Conversation("Study prompt")
        for number in range(20):
            request = conversation.messages_for(f"Question {number}")
            self.assertEqual(request[0], {"role": "system", "content": "Study prompt"})
            self.assertLessEqual(len(request) - 1, 10)
            self.assertEqual(request[-1]["content"], f"Question {number}")
            conversation.add_message("user", f"Question {number}")
            conversation.add_message("assistant", f"Answer {number}")
            self.assertLessEqual(len(conversation.messages) - 1, 10)
        self.assertEqual(
            [message["content"] for message in conversation.messages[1:]],
            [item for number in range(15, 20) for item in (f"Question {number}", f"Answer {number}")],
        )


class PromptAndApiTests(unittest.TestCase):
    def test_safe_api_error_messages(self):
        request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        unauthorized = httpx.Response(401, request=request)
        limited = httpx.Response(429, request=request)
        errors = [
            AuthenticationError("private detail", response=unauthorized, body=None),
            RateLimitError("private detail", response=limited, body=None),
            APIConnectionError(request=request),
        ]
        messages = [main.api_error_message(error) for error in errors]
        self.assertIn("Invalid Groq API key", messages[0])
        self.assertIn("rate limit", messages[1])
        self.assertIn("connect", messages[2])
        self.assertTrue(all("private detail" not in message for message in messages))

    def test_templates_and_commands(self):
        self.assertIn("simple definition", explain_concept("Python decorators"))
        self.assertIn("practical example", explain_concept("Python decorators"))
        self.assertIn("short summary", explain_concept("Python decorators"))
        self.assertIn("5", quiz_me("Python functions"))
        self.assertIn("numbered", quiz_me("Python functions"))
        self.assertIn("Do not show the answers", quiz_me("Python functions"))
        self.assertEqual(main.prepare_question("/explain Python decorators"), explain_concept("Python decorators"))
        self.assertEqual(main.prepare_question("/quiz Python functions"), quiz_me("Python functions"))
        self.assertEqual(main.prepare_question("Normal question"), "Normal question")
        self.assertIsNone(main.prepare_question("/unknown topic"))

    def test_ask_llm_sends_full_history_and_handles_empty_response(self):
        client = Mock()
        client.chat.completions.create.return_value = completion(" Answer ")
        messages = [
            {"role": "system", "content": "Study prompt"},
            {"role": "user", "content": "First question"},
            {"role": "assistant", "content": "First answer"},
            {"role": "user", "content": "Follow-up"},
        ]
        self.assertEqual(main.ask_llm(client, messages), "Answer")
        self.assertEqual(client.chat.completions.create.call_args.kwargs["messages"], messages)
        self.assertEqual(client.chat.completions.create.call_args.kwargs["model"], main.MODEL)
        client.chat.completions.create.return_value = SimpleNamespace(choices=[])
        self.assertEqual(main.ask_llm(client, messages), "")


class SaveLoadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "conversation.json"
        self.subject = "Python"
        self.conversation = Conversation(studybuddy_system_prompt(self.subject))
        self.conversation.add_message("user", "What is a list?")
        self.conversation.add_message("assistant", "A mutable sequence.")

    def tearDown(self):
        self.temp.cleanup()

    def test_save_load_restores_subject_and_history(self):
        main.save_conversation(self.conversation, self.subject, "test-secret", self.path)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"subject", "messages"})
        self.assertEqual(data["messages"], self.conversation.messages)
        self.assertNotIn("test-secret", self.path.read_text(encoding="utf-8"))
        subject, restored = main.load_conversation(self.path)
        self.assertEqual(subject, self.subject)
        self.assertEqual(restored.messages, self.conversation.messages)

    def test_missing_and_malformed_files(self):
        with self.assertRaises(FileNotFoundError):
            main.load_conversation(self.path)
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            main.load_conversation(self.path)

    def test_rejects_invalid_role_and_duplicate_system(self):
        for role in ("admin", "system"):
            data = {"subject": "Python", "messages": [
                {"role": "system", "content": studybuddy_system_prompt("Python")},
                {"role": "user", "content": "Question"},
                {"role": role, "content": "Bad answer"},
            ]}
            self.path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                main.load_conversation(self.path)

    def test_rejects_conflicting_subject_and_incomplete_turn(self):
        data = {"subject": "DBMS", "messages": self.conversation.messages}
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            main.load_conversation(self.path)
        data = {"subject": "Python", "messages": self.conversation.messages[:-1]}
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            main.load_conversation(self.path)

    def test_loaded_history_is_trimmed(self):
        messages = [self.conversation.messages[0]]
        for number in range(16):
            messages += [{"role": "user", "content": f"Q{number}"}, {"role": "assistant", "content": f"A{number}"}]
        self.path.write_text(json.dumps({"subject": "Python", "messages": messages}), encoding="utf-8")
        _, restored = main.load_conversation(self.path)
        self.assertEqual(len(restored.messages), 11)
        self.assertEqual(restored.messages[1]["content"], "Q11")
        self.assertEqual(restored.messages[0], messages[0])

    def test_refuses_to_save_api_key(self):
        self.conversation.add_message("user", "Here is gsk_fake")
        self.conversation.add_message("assistant", "Do not share secrets.")
        with self.assertRaises(ValueError):
            main.save_conversation(self.conversation, self.subject, "test-secret", self.path)
        self.assertFalse(self.path.exists())


class TerminalTests(unittest.TestCase):
    def test_explain_quiz_and_follow_up_retain_context(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}), patch.object(main, "Groq") as groq_client:
            api = groq_client.return_value.chat.completions.create
            api.side_effect = [completion("Decorators wrap functions."), completion("They add behavior."), completion("1. What is a decorator?")]
            inputs = iter(["1", "/explain Python decorators", "Can you simplify that?", "/quiz Python decorators", "quit"])
            output = []
            main.chatbot(lambda _: next(inputs), output.append)
            self.assertEqual(api.call_count, 3)
            first = api.call_args_list[0].kwargs["messages"]
            second = api.call_args_list[1].kwargs["messages"]
            third = api.call_args_list[2].kwargs["messages"]
            self.assertIn("simple definition", first[-1]["content"])
            self.assertEqual(second[1]["content"], first[-1]["content"])
            self.assertEqual(second[2]["content"], "Decorators wrap functions.")
            self.assertEqual(second[-1]["content"], "Can you simplify that?")
            self.assertIn("numbered questions", third[-1]["content"])
            self.assertEqual([message["role"] for message in third], ["system", "user", "assistant", "user", "assistant", "user"])

    def test_missing_key_is_reported_without_starting_client(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(main, "load_dotenv"), patch.object(main, "Groq") as groq_client:
            output = []
            main.chatbot(output_func=output.append)
            groq_client.assert_not_called()
            self.assertTrue(any("GROQ_API_KEY is missing" in line for line in output))

    def test_save_and_load_commands_restore_subject(self):
        restored = Conversation(studybuddy_system_prompt("DBMS"))
        restored.add_message("user", "What is a table?")
        restored.add_message("assistant", "A set of rows and columns.")
        with (
            patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}),
            patch.object(main, "Groq") as groq_client,
            patch.object(main, "save_conversation") as save,
            patch.object(main, "load_conversation", return_value=("DBMS", restored)) as load,
        ):
            groq_client.return_value.chat.completions.create.return_value = completion("It stores records.")
            output = []
            inputs = iter(["1", "/save", "/load", "What does it store?", "exit"])
            main.chatbot(lambda _: next(inputs), output.append)
            save.assert_called_once()
            load.assert_called_once()
            sent = groq_client.return_value.chat.completions.create.call_args.kwargs["messages"]
            self.assertIn("DBMS", sent[0]["content"])
            self.assertEqual(sent[1]["content"], "What is a table?")
            self.assertEqual(sent[-1]["content"], "What does it store?")
            self.assertTrue(any("Conversation loaded. Subject: DBMS." in line for line in output))

    def test_week_one_input_subject_exit_and_interrupt(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}), patch.object(main, "Groq"):
            output = []
            inputs = iter(["bad", "1", "", "/unknown", "quit"])
            main.chatbot(lambda _: next(inputs), output.append)
            self.assertTrue(any("Please enter a number" in line for line in output))
            self.assertTrue(any("Please enter a question" in line for line in output))
            self.assertTrue(any("Unknown command" in line for line in output))
            self.assertEqual(output[-1], "Goodbye.")

            output = []
            def interrupt(_):
                raise KeyboardInterrupt
            main.chatbot(interrupt, output.append)
            self.assertEqual(output[-1], "\nGoodbye.")

    def test_failed_and_empty_calls_leave_history_unchanged(self):
        request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}), patch.object(main, "Groq") as groq_client:
            api = groq_client.return_value.chat.completions.create
            api.side_effect = [APIConnectionError(request=request), completion(""), completion("Final answer")]
            output = []
            inputs = iter(["1", "Failed question", "Empty question", "Good question", "exit"])
            main.chatbot(lambda _: next(inputs), output.append)
            for call in api.call_args_list:
                self.assertEqual(len(call.kwargs["messages"]), 2)
            self.assertTrue(any("connect" in line for line in output))
            self.assertTrue(any("empty response" in line for line in output))
            self.assertTrue(any("StudyBuddy: Final answer" in line for line in output))


if __name__ == "__main__":
    unittest.main()
