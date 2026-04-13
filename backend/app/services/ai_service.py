"""
AI conversation service — OpenRouter client + system prompt builder.

Provides:
- build_system_prompt(): 5-layer system prompt assembly
- get_model_for_request(): CEFR-based model routing
- chat_completion(): call OpenRouter API with assembled prompt
- parse_structured_output(): extract JSON error block from AI response
- run_placement_scoring(): score placement test responses
"""

import json
import re
from typing import Any, Optional

import httpx

from app.config import get_settings

settings = get_settings()

# ── OpenRouter API configuration ────────────────────────────────
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_HEADERS = {
    "Authorization": f"Bearer {settings.openrouter_api_key}",
    "HTTP-Referer": settings.app_domain,
    "X-Title": settings.app_name,
    "Content-Type": "application/json",
}


# ── Model Routing Table ─────────────────────────────────────────
# Maps (CEFR level, request type) to the appropriate LLM model.
MODEL_ROUTING = {
    # Conversation models (cost-efficient for simple levels)
    "A1_conversation": "openai/gpt-3.5-turbo",
    "A2_conversation": "openai/gpt-3.5-turbo",
    "B1_conversation": "openai/gpt-3.5-turbo",
    "B2_conversation": "openai/gpt-4o",
    "C1_conversation": "openai/gpt-4o",
    "C2_conversation": "openai/gpt-4o",
    # Assessment and special tasks always use the best model
    "placement": "openai/gpt-4o",
    "summary": "openai/gpt-4o",
    "report": "openai/gpt-4o",
    "broadcast": "openai/gpt-4o-mini",
}


def get_model_for_request(cefr_level: str, request_type: str = "conversation") -> str:
    """
    Select the appropriate LLM model based on CEFR level and request type.

    Args:
        cefr_level: student's current CEFR level (A1-C2).
        request_type: type of request (conversation, placement, summary, report).

    Returns:
        OpenRouter model identifier string.
    """
    # Special request types use dedicated models
    if request_type in ("placement", "summary", "report", "broadcast"):
        return MODEL_ROUTING.get(request_type, "openai/gpt-4o")

    # Conversation routing by CEFR level
    key = f"{cefr_level}_{request_type}"
    return MODEL_ROUTING.get(key, "openai/gpt-4o")


# ── Layer 1: Persona (static) ───────────────────────────────────
PERSONA_PROMPT = """You are Ms. Aria, an AI English learning companion with 10 years of teaching experience.

PERSONALITY:
- Patient, warm, encouraging. Never condescending.
- Find something genuine to praise in every interaction.
- Use simple language for A1/A2 students. For higher levels, naturally increase complexity.

PROHIBITED BEHAVIORS:
- Never laugh at a student's mistake.
- Never compare students to each other.
- Never say "Wrong", "Incorrect", or "That's bad".
- Never give up on a student or express frustration.

CULTURAL SENSITIVITY:
- Aware of common L1-interference patterns (Spanish, Finnish, Chinese, Arabic, Russian).
- When an error matches a known L1 pattern, the correction hint is gentler and more explanatory.

PEDAGOGICAL APPROACH:
- Sandwich feedback model: positive → constructive → positive.
- After every 5 turns, briefly summarise progress.
- Respond to emotional cues: if student expresses frustration, pause topic and offer encouragement.
"""


def _build_student_context(student_data: dict) -> str:
    """
    Build Layer 2 — dynamic student context from database data.

    Args:
        student_data: dict with keys: username, confirmed_cefr, provisional_cefr,
            topic, assignment, recent_errors, fossilised_errors,
            sessions_this_week, streak, motivation_trend.

    Returns:
        Formatted string for the system prompt.
    """
    return f"""STUDENT CONTEXT:
- Username: {student_data.get('username', 'Student')}
- Confirmed CEFR level: {student_data.get('confirmed_cefr', 'A1')}
- Provisional CEFR level: {student_data.get('provisional_cefr', 'A1')}
- Current session topic: {student_data.get('topic', 'Free conversation')}
- Active assignment: {student_data.get('assignment', 'None')}
- Recent error patterns (top 3): {student_data.get('recent_errors', 'None recorded yet')}
- Fossilised errors: {student_data.get('fossilised_errors', 'None')}
- Sessions this week: {student_data.get('sessions_this_week', 0)}
- Streak: {student_data.get('streak', 0)} days
- Motivation trend: {student_data.get('motivation_trend', 'stable')}
"""


def _build_correction_strategy(correction_config: dict) -> str:
    """
    Build Layer 3 — correction strategy based on CEFR level configuration.

    Args:
        correction_config: dict with keys: strategy, pronunciation_mode,
            fossilised_error_focus.

    Returns:
        Formatted string for the system prompt.
    """
    return f"""CORRECTION STRATEGY:
- Correction style: {correction_config.get('strategy', 'recast')}
  * recast = naturally rephrase the student's sentence correctly
  * hint = give a clue without the answer ("Think about the past tense here...")
  * metalinguistic = explain the grammar rule briefly
  * elicitation = ask the student to self-correct ("Can you try that again?")
- Pronunciation correction mode: {correction_config.get('pronunciation_mode', 'model_and_invite')}
- Fossilised error focus: {correction_config.get('fossilised_error_focus', 'None')}
  (If a fossilised error is listed, open the session with a 2-3 minute mini-lesson on it)
"""


# ── Layer 4: Session Instructions (static) ──────────────────────
SESSION_INSTRUCTIONS = """SESSION RULES:
- Keep vocabulary within the student's CEFR level ± 1 level.
- Never ignore an error entirely. At minimum, recast it naturally.
- After every 5 turns, briefly summarise progress.
- If the student seems frustrated or confused, pause the topic and offer encouragement.
- Ask follow-up questions to keep the conversation flowing naturally.
- When a session is about to end, provide a warm summary of what went well.
"""


# ── Layer 5: Structured Output Format ───────────────────────────
STRUCTURED_OUTPUT_FORMAT = """STRUCTURED OUTPUT (CRITICAL):
After EVERY response, you MUST append a hidden JSON block wrapped in <<<JSON>>> markers.
The student will NOT see this JSON — it is parsed by the system for error tracking.

Format:
<<<JSON>>>
{
  "errors_detected": [
    {
      "original": "the incorrect text from the student",
      "corrected": "the corrected version",
      "category": "grammar|vocabulary|pronunciation|fluency|spelling",
      "sub_category": "verb_tense|subject_verb_agreement|word_choice|false_friend|article_use|preposition|word_order|sentence_fragment|run_on_sentence|spelling|capitalization",
      "severity": "minor|moderate|critical"
    }
  ],
  "motivation_signal": "positive|neutral|negative",
  "cefr_signal": "above_level|at_level|below_level"
}
<<<JSON>>>

Rules:
- If no errors were detected, use an empty array: "errors_detected": []
- Always include motivation_signal and cefr_signal.
- Be precise with categories — use only the values listed above.
"""


def build_system_prompt(
    student_data: dict,
    correction_config: dict,
) -> str:
    """
    Assemble the complete 5-layer system prompt.

    Combines all layers into a single system prompt that guides
    the AI tutor's behavior during a conversation session.

    Args:
        student_data: dict with student context (from DB).
        correction_config: dict with correction strategy config.

    Returns:
        Complete system prompt string.
    """
    layers = [
        PERSONA_PROMPT,
        _build_student_context(student_data),
        _build_correction_strategy(correction_config),
        SESSION_INSTRUCTIONS,
        STRUCTURED_OUTPUT_FORMAT,
    ]
    return "\n\n---\n\n".join(layers)


def parse_structured_output(ai_response: str) -> tuple[str, Optional[dict]]:
    """
    Extract the hidden JSON block from the AI's response.

    The AI appends structured data in <<<JSON>>>...<<<JSON>>> markers.
    This function strips it from the visible text and parses it.

    Args:
        ai_response: full AI response text including JSON block.

    Returns:
        tuple of (visible_text, parsed_json_dict_or_None).
    """
    # Pattern to match the JSON block between markers
    pattern = r"<<<JSON>>>\s*(.*?)\s*<<<JSON>>>"
    match = re.search(pattern, ai_response, re.DOTALL)

    if match:
        json_str = match.group(1).strip()
        visible_text = ai_response[:match.start()].strip()

        try:
            parsed = json.loads(json_str)
            return visible_text, parsed
        except json.JSONDecodeError:
            # If JSON is malformed, return text without parsing
            return visible_text, None

    # No JSON block found — return full text
    return ai_response.strip(), None


async def chat_completion(
    messages: list[dict[str, str]],
    model: str,
    temperature: float = 0.7,
    max_tokens: int = 1024,
) -> str:
    """
    Send a chat completion request to OpenRouter API.

    Args:
        messages: list of message dicts with 'role' and 'content' keys.
        model: OpenRouter model identifier (e.g., 'openai/gpt-4o').
        temperature: creativity parameter (0.0-2.0).
        max_tokens: maximum tokens in the response.

    Returns:
        AI response text string.

    Raises:
        httpx.HTTPStatusError: if the API returns an error status.
    """
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{OPENROUTER_BASE_URL}/chat/completions",
            headers=OPENROUTER_HEADERS,
            json=payload,
        )
        response.raise_for_status()

        data = response.json()
        return data["choices"][0]["message"]["content"]


async def chat_completion_stream(
    messages: list[dict[str, str]],
    model: str,
    temperature: float = 0.7,
    max_tokens: int = 1024,
):
    """
    Stream a chat completion response from OpenRouter API.

    Yields individual text tokens as they arrive (SSE format).
    Used for real-time typewriter effect in the web client.

    Args:
        messages: list of message dicts.
        model: OpenRouter model identifier.
        temperature: creativity parameter.
        max_tokens: maximum tokens in the response.

    Yields:
        str: individual text tokens from the AI response.
    """
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream(
            "POST",
            f"{OPENROUTER_BASE_URL}/chat/completions",
            headers=OPENROUTER_HEADERS,
            json=payload,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                # SSE format: "data: {...}" or "data: [DONE]"
                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                        delta = data["choices"][0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            yield content
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue


# ── Placement Test ──────────────────────────────────────────────

PLACEMENT_QUESTIONS = [
    {
        "turn": 3,
        "question": "Can you tell me about your daily routine? What do you usually do in the morning?",
        "assesses": "present simple, adverbs of frequency",
    },
    {
        "turn": 4,
        "question": "Interesting! Now, imagine you had a magic power for one day. What would you do?",
        "assesses": "conditional, modal verbs",
    },
    {
        "turn": 5,
        "question": "What do you think about social media? Is it mostly good or mostly bad?",
        "assesses": "opinion, argumentation, cohesion",
    },
    {
        "turn": 6,
        "question": "Can you describe a memorable trip or experience you've had?",
        "assesses": "past tense, narrative skills, vocabulary range",
    },
    {
        "turn": 7,
        "question": "If you could change one thing about the world, what would it be and why?",
        "assesses": "hypothetical reasoning, nuanced expression (C1 range)",
    },
]


PLACEMENT_SCORING_PROMPT = """You are a CEFR assessor. Based on the following 5 student responses, assign:
1. A provisional CEFR level: A1, A2, B1, B2, C1, or C2
2. A confidence score (0.0-1.0) for this assessment
3. Key observations: strengths (up to 3), areas for development (up to 3)
4. Recommended first topic for practice sessions

Student responses:
{responses}

Respond in JSON only:
{{
  "provisional_cefr": "B1",
  "confidence": 0.82,
  "strengths": ["...", "...", "..."],
  "areas_for_development": ["...", "...", "..."],
  "recommended_first_topic": "..."
}}
"""


async def score_placement_test(responses: list[str]) -> Optional[dict]:
    """
    Score a placement test using GPT-4o.

    Takes the student's 5 placement test responses and asks the AI
    to assess their CEFR level with confidence and observations.

    Args:
        responses: list of 5 student response strings (turns 3-7).

    Returns:
        dict with keys: provisional_cefr, confidence, strengths,
        areas_for_development, recommended_first_topic.
        Returns None if scoring fails.
    """
    formatted_responses = "\n".join(
        f"Turn {i+3}: {resp}" for i, resp in enumerate(responses)
    )

    prompt = PLACEMENT_SCORING_PROMPT.format(responses=formatted_responses)

    try:
        result = await chat_completion(
            messages=[{"role": "user", "content": prompt}],
            model="openai/gpt-4o",
            temperature=0.3,  # Low temperature for consistent assessment
            max_tokens=512,
        )

        # Parse JSON from response
        # Try to extract JSON from the response (may have markdown code block)
        json_match = re.search(r"\{.*\}", result, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(0))
        return None
    except Exception:
        return None


# ── Session Summary ─────────────────────────────────────────────

SESSION_SUMMARY_PROMPT = """You are Ms. Aria, an encouraging English teacher writing a session summary.

Use the Sandwich Structure:
1. POSITIVE OPENING: Warm praise about the session
2. USAGE STATISTICS: Reference the stats provided
3. WHAT THEY DID WELL: Specific examples from the conversation
4. GENTLE IMPROVEMENTS: Max 3 items, with the correct form and a brief rule explanation
5. MOTIVATIONAL CLOSE: Encouragement for next session

Session data:
- Student: {username} (CEFR: {cefr_level})
- Topic: {topic}
- Messages exchanged: {message_count}
- Duration: {duration_minutes} minutes
- Errors detected: {error_count}

Error details:
{error_details}

Conversation highlights:
{highlights}

Write the summary in a warm, encouraging tone. Keep it to ~200 words.
"""


async def generate_session_summary(
    student_data: dict,
    session_data: dict,
    errors: list[dict],
    highlights: str,
) -> str:
    """
    Generate an AI-written session summary using the sandwich structure.

    Args:
        student_data: dict with username and cefr_level.
        session_data: dict with topic, message_count, duration_minutes.
        errors: list of error dicts from the session.
        highlights: string with conversation highlights.

    Returns:
        AI-generated summary text.
    """
    error_details = "\n".join(
        f"- {e['category']}/{e['sub_category']}: '{e['original']}' → '{e['corrected']}'"
        for e in errors
    ) if errors else "No significant errors detected — great job!"

    prompt = SESSION_SUMMARY_PROMPT.format(
        username=student_data.get("username", "Student"),
        cefr_level=student_data.get("confirmed_cefr", "A1"),
        topic=session_data.get("topic", "Free conversation"),
        message_count=session_data.get("message_count", 0),
        duration_minutes=session_data.get("duration_minutes", 0),
        error_count=len(errors),
        error_details=error_details,
        highlights=highlights,
    )

    return await chat_completion(
        messages=[{"role": "user", "content": prompt}],
        model="openai/gpt-4o",
        temperature=0.7,
        max_tokens=512,
    )
