import os
import sys
import json
from pathlib import Path

import aiofiles
from dotenv import load_dotenv
from litellm import acompletion
from litellm.exceptions import APIError
from loguru import logger

load_dotenv()

logger.remove()
logger.add(sys.stdout, level="INFO")


# -----------------------------
# Structured Output Schemas
# -----------------------------

RECOMMENDATIONS_SCHEMA = {
    "name": "recommendations_output",
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "recommendation_set": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "short_desc": {"type": "string"},
                        "long_desc": {"type": "string"},
                        "goal": {
                            "type": "string",
                            "enum": ["augment", "prevent", "recover", "maintain"],
                        },
                        "activity_type": {
                            "type": "string",
                            "enum": ["creative", "exercise", "cognitive", "relax", "social", "time management", "nutrition"],
                        },
                        "categories": {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "enum": [
                                    "health", "wellBeing", "reflection", "success", "happiness",
                                    "physicalActivity", "focus", "time", "motivation", "performance",
                                    "job", "relaxation"
                                ],
                            },
                        },
                        "concerns": {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "enum": [
                                    "goal-setting", "self-motivation", "self-direction", "self-discipline",
                                    "focus", "mindset", "time management", "procrastination", "stress management",
                                    "mental-health", "work-life balance", "sleep quality"
                                ],
                            },
                        },
                        "daytime": {"type": "string", "enum": ["morning", "evening", "night", "any"]},
                        "weekdays": {"type": "string", "enum": ["workdays", "weekend", "week start", "end of workweek", "public holiday", "any"]},
                        "season": {"type": "string", "enum": ["any", "spring", "summer", "autumn", "winter", "holiday season", "summer vacation"]},
                        "weather": {"type": "string", "enum": ["indoors", "outdoors", "any"]},
                        "is_basic": {"type": "boolean"},
                        "is_advanced": {"type": "boolean"},
                        "gender": {"type": "string", "enum": ["any", "male", "female"]},
                    },
                    "required": [
                        "short_desc", "long_desc", "goal", "activity_type",
                        "categories", "concerns", "daytime", "weekdays",
                        "season", "weather", "is_basic", "is_advanced", "gender"
                    ],
                },
            }
        },
        "required": ["recommendation_set"],
    },
    "strict": True,
}

METADATA_SCHEMA = {
    "name": "paper_metadata",
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "title": {
                "type": "string",
                "description": "Paper title, or 'unknown' if not present."
            },
            #"authors": {
            #    "type": "array",
            #    "items": {"type": "string"},
            #    "description": "List of authors' last names; empty list if not present."
            #},
            "publication_year": {
                "type": "integer",
                "minimum": 0,
                "description": "Year published; 0 if not present."
            },
            "publication_venue": {
                "type": "string",
                "description": "Venue name, or 'unknown' if not present."
            }
        },
        "required": ["title", "publication_year", "publication_venue"]
    },
    "strict": True
}


def _parse_structured_content(response) -> dict:
    """
    Parse structured output JSON from LiteLLM/OpenAI-style chat completion response.
    """
    content = response.choices[0].message.content
    if not content:
        raise ValueError("Empty model response content; expected JSON.")
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        raise ValueError(f"Model did not return valid JSON. Content starts with: {content[:200]!r}") from e


async def async_generate_recommendations(input_text: str) -> dict:
    modelname = os.getenv("REC_GENERATION_MODEL")
    instruction_file = os.getenv("REC_GENERATION_INSTRUCTIONS")

    if not modelname:
        raise ValueError("REC_GENERATION_MODEL is not set.")
    if not instruction_file:
        raise ValueError("REC_GENERATION_INSTRUCTIONS is not set.")

    p = Path(instruction_file)
    if not p.exists():
        raise FileNotFoundError(f"Instruction file not found: {p!s}")

    try:
        async with aiofiles.open(p, mode="r", encoding="utf-8", errors="replace") as f:
            instruction_text = await f.read()
    except FileNotFoundError as e:
        raise FileNotFoundError(f"File not found: {e}") from e
    except PermissionError as e:
        raise PermissionError(f"Permission for instruction denied: {e}") from e
    except Exception as e:
        raise Exception(f"Unexpected error occurred while opening instructions file: {e}") from e

    try:
        logger.info("Processing input text for recommendations...")
        response = await acompletion(
            model=modelname,
            messages=[
                {"role": "system", "content": instruction_text},
                {"role": "user", "content": f"Extract recommendations out of this paper: {input_text}"},
            ],
            # Structured Outputs (JSON Schema)
            response_format={
                "type": "json_schema",
                "json_schema": RECOMMENDATIONS_SCHEMA,
            },
            # With strict schema, keep sampling conservative for faithfulness.
            temperature=0.2,
            top_p=1.0,
        )
    except APIError as e:
        raise APIError(f"API error: {e}") from e
    except Exception as e:
        raise Exception(f"Unexpected error: {e}") from e

    parsed = _parse_structured_content(response)

    output = response.to_dict()
    output["instruction"] = Path(instruction_file).stem
    output["output"] = parsed  # { "recommendation_set": [...] }

    rec_count = len(parsed.get("recommendation_set", [])) if isinstance(parsed, dict) else 0
    logger.info(f"{rec_count} recommendations generated successfully.")
    return output


async def async_extract_metadata(input_text: str) -> dict:
    modelname = os.getenv("METADATA_EXTRACTION_MODEL")
    if not modelname:
        raise ValueError("METADATA_EXTRACTION_MODEL is not set.")

    try:
        logger.info("Processing input text for metadata extraction...")
        response = await acompletion(
            model=modelname,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract paper metadata only if it appears in the text. "
                        "If missing: title/journal='unknown', authors=[], publication_year=0."
                    ),
                },
                {"role": "user", "content": f"Extract metadata out of this paper: {input_text}"},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": METADATA_SCHEMA,
            },
            temperature=0.0,
            top_p=1.0,
        )
    except APIError as e:
        raise APIError(f"API error: {e}") from e
    except Exception as e:
        raise Exception(f"Unexpected error: {e}") from e

    parsed = _parse_structured_content(response)

    output = response.to_dict()
    output["output"] = parsed  # {title, authors, publication_year, journal}

    logger.info("Metadata extracted successfully.")
    return output
