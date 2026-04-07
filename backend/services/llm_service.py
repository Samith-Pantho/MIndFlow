import os
import requests
import json
import time
from iLogger import Logger
import numpy as np
from typing import Optional, Any
from sqlalchemy.orm import Session
from services.topic_utils import find_matching_missing_topics
from services.prompts import get_extract_topics_prompt, get_topic_connections_prompt, get_validation_prompt
import re

logger = Logger("MindFlow:backend")

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
VALIDATION_MODEL = os.getenv("VALIDATION_MODEL", "llama3.2")
VALID_THRESHOLD = float(os.getenv("VALID_THRESHOLD", "0.6"))  # pass/fail threshold
KIRAN_MODEL_NAME = "kiran2.0"
KIRAN_INFERENCE_URL = os.getenv("KIRAN_INFERENCE_URL", "http://kiran-inference:8000")

def _call_ollama(messages: list[dict], model: str, format: str = "json", timeout: int = 120, max_retries: int = 2) -> str | None:
    """Helper to call Ollama Chat API with system/user messages."""
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    if format == "json":
        payload["format"] = "json"

    retry_delay = 5
    for attempt in range(max_retries):
        try:
            response = requests.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json=payload,
                timeout=timeout
            )
            response.raise_for_status()
            result_json = response.json()
            # Ollama chat API returns response in message['content']
            response_text = result_json.get("message", {}).get("content", "")
            return response_text
        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                logger.warning(f"Ollama timeout on attempt {attempt + 1}, retrying in {retry_delay}s...")
                time.sleep(retry_delay)
                retry_delay *= 2
            else:
                logger.error(f"Ollama API timed out after {max_retries} attempts.")
        except Exception as e:
            logger.error(f"Error calling Ollama Chat API: {e}")
            break
    return None

def _call_kiran_inference(prompt: str, system_prompt: str, timeout: int = 500) -> str | None:
    """Helper to call dedicated Kiran Inference Server."""
    payload = {
        "prompt": prompt,
        "system_prompt": system_prompt,
        "max_new_tokens": 500
    }
    
    try:
        response = requests.post(
            f"{KIRAN_INFERENCE_URL}/generate",
            json=payload,
            timeout=timeout
        )
        response.raise_for_status()
        result = response.json()
        return result.get("response", "")
    except Exception as e:
        logger.error(f"Error calling Kiran Inference Server: {e}")
        return None

def call_llm(prompt: str, format: str = "json", max_retries: int = 2, timeout: int = 120, model: str | None = None, system_prompt: str | None = None) -> Any:
    """
    Submits a prompt to an LLM via Ollama (Chat API) or dedicated kiran-inference server.
    """
    model_to_use = model or VALIDATION_MODEL
    # Default system prompt if none provided
    sys_prompt = system_prompt or "You are an AI assistant that evaluates a student's concept flow graph for an educational exercise."
    
    # Prepare messages for Chat API
    messages = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": prompt}
    ]
    
    # Logic for Kiran model: Try dedicated inference server
    if KIRAN_MODEL_NAME in model_to_use.lower():
        logger.info(f"Kiran model detected. Calling Kiran Inference Server for {model_to_use}...")
        return _call_kiran_inference(prompt, sys_prompt, timeout=300)
    else:
        # Standard logic for other models (non-Kiran) - always use Ollama
        logger.info(f"Calling Ollama Chat API for {model_to_use}...")
        return _call_ollama(messages, model_to_use, format, timeout, max_retries)

def extract_topics_from_text(text: str) -> list[str]:
    """Phase 1: Uses Ollama to extract ONLY main topic names from a text chunk.
    Returns a simple list of topic name strings."""
    prompt_struct = get_extract_topics_prompt(text)
    response_text = call_llm(
        prompt=prompt_struct["user"],
        system_prompt=prompt_struct["system"],
        format=None,
        timeout=60
    )

    if not response_text:
        return []

    # Parse bullet list: lines starting with '- '
    topics = []
    for line in response_text.splitlines():
        line = line.strip()
        if line.startswith("- "):
            topic = line[2:].strip()
            if topic:
                topics.append(topic)

    logger.info(f"Phase 1 extracted {len(topics)} topics")
    return topics


def extract_connections_from_context(topic: str, all_topics: list[str], context: str) -> dict:
    """Phase 2: Given a topic, the full topic list, and RAG context about the topic,
    asks the LLM to find which topics it connects to and from.
    Returns {topic, connections_to: list, connections_from: list}."""
    prompt_struct = get_topic_connections_prompt(topic, all_topics, context)
    response_text = call_llm(
        prompt=prompt_struct["user"],
        system_prompt=prompt_struct["system"],
        format=None,
        timeout=60
    )

    if not response_text:
        return {"topic": topic, "connections_to": [], "connections_from": []}

    # Parse: "Connected To: [A, B]" and "Connected From: [C]"
    to_match = re.search(r"Connected To:\s*\[([^\]]*)\]", response_text, re.IGNORECASE)
    from_match = re.search(r"Connected From:\s*\[([^\]]*)\]", response_text, re.IGNORECASE)

    def parse_list(m) -> list[str]:
        if not m or not m.group(1).strip():
            return []
        return [c.strip().strip('"').strip("'") for c in m.group(1).split(",") if c.strip()]

    result = {
        "topic": topic,
        "connections_to": parse_list(to_match),
        "connections_from": parse_list(from_match),
    }
    logger.info(f"Phase 2 connections for '{topic}': to={result['connections_to']}, from={result['connections_from']}")
    return result

def _extract_flow_topics(flow_data: dict) -> list[dict]:
    """
    Extract topic names from flow nodes.
    Each node's 'label' becomes the topic name.
    """
    extracted = []

    for node in flow_data.get("nodes", []):
        data = node.get("data", {})
        label = data.get("label", "").strip()
        if not label:
            continue

        extracted.append({"topic": label})

    return extracted


def validate_flow_with_rag(flow_data: dict, document_id: int, db: Session = None, *, model: str | None = None):
    """
    Validates the student's flow graph against the expected topic graph stored in the DB.
    No RAG context is used; instead the full topic graph (with connections) is passed to the LLM.
    """
    from models.topic import Topic

    # 1. Extract topics from the student's flow
    flow_topic_dicts = _extract_flow_topics(flow_data)
    flow_topic_names = [t["topic"] for t in flow_topic_dicts]

    # 2. Fetch expected topics with connections from DB
    db_topics_with_connections: list[dict] = []
    if db:
        rows = db.query(Topic).filter(Topic.document_id == document_id).all()
        seen: set[str] = set()
        for t in rows:
            if t.topic_name and t.topic_name not in seen:
                seen.add(t.topic_name)
                db_topics_with_connections.append({
                    "topic": t.topic_name,
                    "connections_to": [s.strip() for s in t.connected_to.split(",") if s.strip()] if t.connected_to else [],
                    "connections_from": [s.strip() for s in t.connected_from.split(",") if s.strip()] if t.connected_from else [],
                })

    db_topic_names = [t["topic"] for t in db_topics_with_connections]

    # 3. Semantic matching to find missing topics
    matching_names, missing_names = find_matching_missing_topics(db_topic_names, flow_topic_names)

    total_topics = len(db_topics_with_connections)
    missing_count = len(missing_names)

    # 4. Simplify flow JSON (label-based edges)
    id_to_label = {
        node.get("id"): node.get("data", {}).get("label", "").strip()
        for node in flow_data.get("nodes", [])
    }
    semantic_edges = [
        {"source": id_to_label.get(e.get("source")), "target": id_to_label.get(e.get("target"))}
        for e in flow_data.get("edges", [])
        if id_to_label.get(e.get("source")) and id_to_label.get(e.get("target"))
    ]
    compact_flow_json = json.dumps({
        "flow_topics": flow_topic_dicts,
        "flow_edges": semantic_edges
    }).replace("\n", "")

    # 5. Build and call LLM with new prompt (no RAG context)
    prompt_struct = get_validation_prompt(
        flow_json=compact_flow_json,
        topics_with_connections=db_topics_with_connections,
        total_topics=total_topics,
        missing_count=missing_count,
    )

    logger.info(f"Validation prompt length: {len(prompt_struct['user'])} chars (~{len(prompt_struct['user']) // 4} tokens)")
    response_text = call_llm(
        prompt=prompt_struct["user"],
        system_prompt=prompt_struct["system"],
        format="json",
        timeout=120,
        model=model
    )

    if response_text:
        # Parse JSON from response using regex for robustness
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if json_match:
            try:
                parsed = json.loads(json_match.group(0))
                raw_points = parsed.get("points")
                try:
                    points = float(raw_points)
                except (TypeError, ValueError):
                    logger.error(f"LLM response missing valid 'points' field: {parsed}")
                    return {
                        "is_valid": False,
                        "feedback": f"The model returned an unusable response. Try a different model.\n\nRaw output: {response_text[:500]}",
                        "points": 0.0,
                    }

                # Normalise points to a float and derive is_valid from threshold
                parsed["points"] = points
                parsed.pop("is_valid", None)
                parsed["is_valid"] = points >= VALID_THRESHOLD
                parsed.setdefault("feedback", "")
                return parsed
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse LLM JSON response: {e}")

        return {
            "is_valid": False,
            "feedback": f"The model did not return valid JSON. Try a different model.\n\nRaw output: {response_text[:500]}",
            "points": 0.0,
        }

    return {
        "is_valid": False,
        "feedback": "Failed to get a response from the evaluation service.",
        "points": 0.0,
    }