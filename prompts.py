"""StudyBuddy instructions and simple study prompt templates."""


def studybuddy_system_prompt(subject: str) -> str:
    return (
        "You are StudyBuddy, a helpful AI study assistant. "
        f"The learner's selected subject is {subject}. "
        "Explain concepts clearly and accurately in a friendly, patient tone. "
        "Use relevant examples when helpful, and use earlier conversation context "
        "for follow-up questions. Stay focused on the selected subject when relevant. "
        "If you are unsure, say so rather than guessing. Do not invent facts or "
        "sources, and do not claim to have performed actions you did not perform."
    )


def explain_concept(topic: str) -> str:
    return (
        f"Explain {topic} for a learner. Give a simple definition, a clear "
        "explanation, one practical example, and a short summary."
    )


def quiz_me(topic: str, num_questions: int = 5) -> str:
    return (
        f"Create {num_questions} clearly numbered questions about {topic} at an "
        "appropriate difficulty for a learner. Do not show the answers unless I ask."
    )
