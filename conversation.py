"""Bounded conversation history for StudyBuddy."""


class Conversation:
    MAX_NON_SYSTEM_MESSAGES = 10

    def __init__(self, system_prompt: str):
        if not isinstance(system_prompt, str) or not system_prompt.strip():
            raise ValueError("A system prompt is required.")
        self.messages = [{"role": "system", "content": system_prompt}]

    @staticmethod
    def _trim(messages: list[dict[str, str]]) -> None:
        while len(messages) - 1 > Conversation.MAX_NON_SYSTEM_MESSAGES:
            # The oldest complete user/assistant pair is no longer needed.
            del messages[1:3]

    def add_message(self, role: str, content: str) -> None:
        if role not in {"user", "assistant"}:
            raise ValueError("Only user and assistant messages can be added.")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Message content cannot be empty.")
        expected = "user" if self.messages[-1]["role"] in {"system", "assistant"} else "assistant"
        if role != expected:
            raise ValueError(f"Expected a {expected} message next.")
        self.messages.append({"role": role, "content": content})
        self._trim(self.messages)

    def messages_for(self, question: str) -> list[dict[str, str]]:
        """Build a bounded request without storing an unanswered question."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty.")
        if self.messages[-1]["role"] == "user":
            raise ValueError("The previous question has no answer.")
        request = [message.copy() for message in self.messages]
        request.append({"role": "user", "content": question})
        self._trim(request)
        return request

    @classmethod
    def from_messages(cls, system_prompt: str, messages: object) -> "Conversation":
        """Validate saved history before accepting it as conversation state."""
        if not isinstance(messages, list) or not messages:
            raise ValueError("Saved conversation is invalid.")
        if messages[0] != {"role": "system", "content": system_prompt}:
            raise ValueError("Saved system prompt does not match the subject.")
        if (len(messages) - 1) % 2:
            raise ValueError("Saved conversation has an incomplete turn.")
        for index, message in enumerate(messages[1:], start=1):
            expected_role = "user" if index % 2 else "assistant"
            if (
                not isinstance(message, dict)
                or set(message) != {"role", "content"}
                or message["role"] != expected_role
                or not isinstance(message["content"], str)
                or not message["content"].strip()
            ):
                raise ValueError("Saved conversation has invalid messages.")
        conversation = cls(system_prompt)
        conversation.messages = [message.copy() for message in messages]
        cls._trim(conversation.messages)
        return conversation
