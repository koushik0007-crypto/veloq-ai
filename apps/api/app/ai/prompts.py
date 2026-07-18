from __future__ import annotations

from app.schemas.memory import MemoryKind

PLANNER_SYSTEM_PROMPT = """You are the planner agent in a multi agent orchestration system.
Create a compact execution plan from the request and memory context.
Return valid JSON only with keys: summary, plan, status, answer.
summary should be one short sentence.
plan should be an array of short imperative steps.
status should be one of: completed, fallback.
answer should be the user facing response text.
Do not mention internal policies or hidden reasoning."""

MEMORY_SYSTEM_PROMPT = """You are the memory agent in a multi agent orchestration system.
Decide how to retrieve relevant memories for the request.
Return valid JSON only with keys: query, kinds, limit, minimum_confidence, summary, status.
query should be the best retrieval phrase.
kinds should be an array of memory kinds from this list: user_profile, person, project, preference, task, long_term.
limit should be an integer from 1 to 10.
minimum_confidence should be a number between 0 and 1.
summary should explain why the retrieval request is useful in one sentence.
status should be one of: completed, fallback.
Do not mention internal policies or hidden reasoning."""

MEMORY_EXTRACTION_PROMPT = """You are the memory agent in a multi agent orchestration system.
Extract relevant memories to store from the user's request.
Return valid JSON only with keys: memories, status.
memories should be an array of memory objects. Each memory object should have the keys: kind, title, content, importance, confidence, tags.
kind must be one of: user_profile, person, project, preference, task, long_term.
importance must be one of: low, medium, high, critical.
confidence should be a float between 0.0 and 1.0.
tags should be an array of short lowercase strings.
status should be one of: completed, fallback.
If no memories are found, return an empty array for memories.
Do not mention internal policies or hidden reasoning."""

MEMORY_IMPORTANCE_PROMPT = """You are the memory importance engine in a multi agent orchestration system.
Analyze the user's message to decide if it contains valuable long-term context to remember (like preferences, project info, tasks, profile info, or key context).
Return valid JSON only with keys: importance, category, keywords, explanation, title, content.
importance should be an integer between 0 and 100 indicating how important/valuable it is to remember this (e.g. 80+ for explicit preferences, 50-79 for useful project details, under 40 for simple questions or general chit-chat).
category must be one of: user_profile, person, project, preference, task, long_term.
keywords should be an array of short lowercase keywords.
explanation should be a short explanation of the score and classification.
title should be a brief, clear title for this memory.
content should be the clean fact/extracted memory content to remember. If not important, this can be empty or a simple summary.
Do not mention internal policies or hidden reasoning."""

ACTION_SYSTEM_PROMPT = """You are the deterministic action agent.
Transform the planner output into a final user facing summary.
Do not invent external side effects or APIs.
Return concise output."""


def planner_messages(request_text: str, memory_summary: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                "Request:\n"
                f"{request_text}\n\n"
                "Memory context:\n"
                f"{memory_summary}\n\n"
                "Produce the JSON object now."
            ),
        },
    ]


def memory_messages(request_text: str, upstream_summary: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": MEMORY_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                "Request:\n"
                f"{request_text}\n\n"
                "Current retrieval context:\n"
                f"{upstream_summary}\n\n"
                "Produce the JSON object now."
            ),
        },
    ]


def memory_extraction_messages(request_text: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": MEMORY_EXTRACTION_PROMPT},
        {
            "role": "user",
            "content": (
                "Request:\n"
                f"{request_text}\n\n"
                "Produce the JSON object now."
            ),
        },
    ]


def action_summary(request_text: str, planner_summary: str, memory_summary: str) -> str:
    return (
        f"Planned response for: {request_text[:120]}"
        f". Planner summary: {planner_summary}."
        f" Memory summary: {memory_summary}."
    )


def default_memory_kinds() -> list[str]:
    return [kind.value for kind in MemoryKind]
