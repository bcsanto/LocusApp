"""
Utilities for working with Anthropic Claude API for structured outputs.

This module provides helpers to:
- Create structured outputs with Claude
- Parse responses into Pydantic models
- Use Claude's reasoning capabilities
"""

from typing import Any, Dict, List, Optional, Type, TypeVar, cast
import json
from pydantic import BaseModel
from anthropic import AsyncAnthropic


T = TypeVar("T", bound=BaseModel)


async def claude_parse_pydantic(
    client: AsyncAnthropic,
    *,
    model: str = "claude-sonnet-4-20250514",
    messages: List[Dict[str, Any]],
    response_format: Type[T],
    system_prompt: Optional[str] = None,
    max_tokens: int = 4096,
) -> T:
    """
    Parse structured output using Claude into the provided Pydantic model type.

    Args:
        client: Anthropic client
        model: Model to use (default: claude-sonnet-4-20250514)
        messages: List of message dicts with 'role' and 'content'
        response_format: Pydantic model class to parse into
        system_prompt: Optional system prompt
        max_tokens: Maximum tokens for response

    Returns:
        Parsed Pydantic model instance
    """
    # Build JSON schema from the Pydantic model
    try:
        schema = response_format.model_json_schema()
    except Exception:
        # Pydantic v1 fallback
        schema = response_format.schema()  # type: ignore[attr-defined]

    # Create schema instruction
    schema_str = json.dumps(schema, indent=2)
    schema_instruction = (
        "You must respond with ONLY a valid JSON object that matches the following JSON Schema. "
        "Do not include any prose, code fences, markdown, or additional text. "
        "Output only the raw JSON object.\n\n"
        f"JSON Schema:\n{schema_str}\n\n"
        "Remember: Output ONLY the JSON object, nothing else."
    )

    # Combine system prompts
    full_system = schema_instruction
    if system_prompt:
        full_system = f"{system_prompt}\n\n{schema_instruction}"

    # Convert messages to Anthropic format
    anthropic_messages = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")

        # Anthropic uses "user" and "assistant" roles
        if role == "system":
            # System messages should be in system parameter, not messages
            continue

        anthropic_messages.append({
            "role": role,
            "content": content
        })

    # Call Claude API
    response = await client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=full_system,
        messages=anthropic_messages,
        temperature=0.0,  # Deterministic for structured output
    )

    # Extract text from response
    text_content = ""
    for block in response.content:
        if hasattr(block, 'text'):
            text_content += block.text

    # Parse JSON
    try:
        # Clean up potential markdown code fences
        cleaned = text_content.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

        data = json.loads(cleaned)

        # Validate and parse into Pydantic model
        try:
            return cast(T, response_format.model_validate(data))
        except Exception:
            return cast(T, response_format.parse_obj(data))  # type: ignore[attr-defined]

    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Structured output parsing failed: invalid JSON in Claude output.\n"
            f"Output was: {text_content[:500]}\n"
            f"Error: {exc}"
        )


async def claude_create_text(
    client: AsyncAnthropic,
    *,
    model: str = "claude-sonnet-4-20250514",
    messages: List[Dict[str, Any]],
    system_prompt: Optional[str] = None,
    max_tokens: int = 4096,
) -> str:
    """
    Create a Claude API call for free-form text generation.

    Args:
        client: Anthropic client
        model: Model to use
        messages: List of message dicts
        system_prompt: Optional system prompt
        max_tokens: Maximum tokens

    Returns:
        Generated text response
    """
    # Convert messages to Anthropic format
    anthropic_messages = []
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")

        if role == "system":
            continue

        anthropic_messages.append({
            "role": role,
            "content": content
        })

    # Call Claude API
    response = await client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system_prompt or "",
        messages=anthropic_messages,
    )

    # Extract text from response
    text_content = ""
    for block in response.content:
        if hasattr(block, 'text'):
            text_content += block.text

    return text_content.strip()
