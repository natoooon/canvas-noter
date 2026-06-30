import anthropic
from config import ANTHROPIC_API_KEY

_client: anthropic.Anthropic | None = None

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 4096
CONTENT_LIMIT = 30_000  # truncate very long inputs


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


def _ask(system: str, user: str) -> str:
    client = _get_client()
    msg = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": user[:CONTENT_LIMIT]}],
    )
    return msg.content[0].text.strip()


def notes_from_page(content: str, title: str, course_name: str) -> str:
    system = (
        "You are an expert academic note-taker. Produce concise, exam-focused notes "
        "from lecture or module content. Use markdown: ## headings, bullet points, "
        "bold for key terms, code blocks for code/formulas. End with a "
        "'## Key Takeaways' section of 3–5 bullet points."
    )
    user = f"Course: {course_name}\nTopic: {title}\n\nContent:\n{content}"
    return _ask(system, user)


def notes_from_transcript(transcript: str, title: str, course_name: str) -> str:
    system = (
        "You are an expert academic note-taker. Given a lecture transcript with "
        "timestamps, produce structured notes: ## headings for major topics, "
        "bullet points for details, bold for key terms and definitions, "
        "and note important timestamps in parentheses e.g. (12:34). "
        "End with '## Key Takeaways' (3–5 bullets) and '## Definitions' if applicable."
    )
    user = f"Course: {course_name}\nLecture: {title}\n\nTranscript:\n{transcript}"
    return _ask(system, user)


def week_summary(week_contents: list[tuple[str, str]], course_name: str, week_label: str) -> str:
    system = (
        "You are an expert academic summarizer. Given the full content of a study week, "
        "write a concise one-page summary a student could review before an exam. "
        "Include: ## Overview (2–3 sentences), ## Core Concepts (bulleted list), "
        "## Important Details, ## Things to Remember. Keep it tight and scannable."
    )
    combined = "\n\n---\n\n".join(f"### {title}\n{body}" for title, body in week_contents)
    user = f"Course: {course_name}\n{week_label}\n\nWeek Content:\n{combined}"
    return _ask(system, user)
