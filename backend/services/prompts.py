import json

def get_extract_topics_prompt(text: str) -> dict:
    """Returns prompts to extract ONLY the main topic names from a text chunk. No connections."""
    system = "You are an AI assistant that identifies key educational concepts in text."
    user = f"""
Extract only the most important core concepts (topics) from the text below.
Return each topic on its own line, prefixed with '- '.
Do NOT include explanations, sub-bullets, connections, or any other text.

Example output:
- Artificial Intelligence
- Machine Learning
- Neural Networks

Text:
{text}
"""
    return {"system": system.strip(), "user": user.strip()}


def get_topic_connections_prompt(topic: str, all_topics: list[str], context: str) -> dict:
    """Returns prompts to find connected topics for a single topic, using RAG context."""
    topics_list = "\n".join(f"- {t}" for t in all_topics)
    system = "You are an AI assistant that identifies conceptual relationships between topics."
    user = f"""
You are given a specific topic and some context about it from a document.
Using ONLY the topics listed below, identify:
1. Which topics does "{topic}" connect TO (i.e. it leads to, causes, or is a prerequisite for)
2. Which topics does "{topic}" connect FROM (i.e. it comes from, is caused by, or builds upon)

Only use topic names from the list. If there are no connections, use empty brackets.

Available topics:
{topics_list}

Context about "{topic}":
{context}

Format your answer exactly like this:
Connected To: [<topic A>, <topic B>]
Connected From: [<topic C>]

Do NOT output any other text.
"""
    return {"system": system.strip(), "user": user.strip()}

def _fmt_topic_list(topics: list) -> str:
    """Format a list of topic dicts (with 'topic' and 'details' keys) for prompt display."""
    if not topics:
        return "(none)"
    lines = []
    for t in topics:
        name = t.get("topic", "")
        details = t.get("details", [])
        if details:
            lines.append(f"  - {name}: [{', '.join(str(d) for d in details)}]")
        else:
            lines.append(f"  - {name}")
    return "\n".join(lines)


def get_validation_prompt(
    flow_json,
    topics_with_connections: list[dict],
    total_topics: int,
    missing_count: int,
) -> dict:
    """Returns structured system and user prompts for flow validation."""
    system = "You are an AI assistant that evaluates a student's concept flow graph for an educational exercise."

    # Format topics with their connections for the prompt
    topic_lines = []
    for t in topics_with_connections:
        name = t.get("topic", "")
        to_str = ", ".join(t.get("connections_to", [])) or "none"
        from_str = ", ".join(t.get("connections_from", [])) or "none"
        topic_lines.append(f"  - {name}  →  [{to_str}]  ←  [{from_str}]")
    topics_block = "\n".join(topic_lines)

    user = f"""
IMPORTANT: Use the precomputed counts exactly. Do NOT invent additional missing topics.

==============================
EXPECTED TOPIC GRAPH
(format: topic → [connected_to] ← [connected_from])
==============================
{topics_block}

==============================
FLOW GRAPH JSON
==============================
{flow_json}

==============================
VALIDATION TASK
==============================
1. Topic Relevance:  are the student's topics relevant to the expected topic graph?
2. Connection Accuracy: do the student's edges reflect the expected connections?
3. Structural Quality: does the overall graph structure make conceptual sense?

==============================
COUNTS (PRECOMPUTED)
==============================
Total expected topics: {total_topics}
Missing topics: {missing_count}

==============================
SCORING GUIDELINES
==============================
Base score = 1.0
- For each expected topic missing from the student's flow, apply a penalty of (0.6 / total_topics).
- For each invalid or completely inaccurate connection, apply a penalty of (0.4 / total_topics).
score = max(0.0, round(1.0 - (missing_penalty + connection_penalty), 2))

Return ONLY valid JSON:
{{
  "feedback": "<explanation of strengths, missing topics, and connection issues>",
  "points": <score between 0.0 and 1.0 rounded to two decimals>
}}
DO NOT output any other text, code or markdown.
"""
    return {"system": system.strip(), "user": user.strip()}
