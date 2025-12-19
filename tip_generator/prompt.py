import os
from litellm import acompletion
from litellm.exceptions import APIError

import aiofiles
from pathlib import Path
from dotenv import load_dotenv
import sys
import json

from loguru import logger

load_dotenv()

logger.remove()
logger.add(sys.stdout, level="INFO")

# format output by calling function
generator_tools = [
    {
        "type": "function",
        "function": {
            "name": "format_output",
            "description": "A function that formats a recommendation and their additional information properly",
            "parameters": {
                "type": "object",
                "properties": {
                    "recommendation_set": {
                        "type": "array",
                        "description": "A set that contains a recommendation and all additional information.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "short_desc": {
                                    "type": "string",
                                    "description": "Write the concise tip based on the input text; precise, concrete, 50–200 characters."
                                },
                                "long_desc": {
                                    "type": "string",
                                    "description": "Introduce the study using indefinite pronouns, max 500 characters, include names and dates in a flowing text."
                                },
                                "goal": {
                                    "type": "string",
                                    "enum": ["augment", "prevent", "recover", "maintain"],
                                    "description": "Choose ONE the goal type for the recommendation. Do not invent new goal types."
                                },
                                "activity_type": {
                                    "type": "string",
                                    "enum": ["creative", "exercise", "cognitive", "relax", "social", "time management", "nutrition"],
                                    "description": "Select the main activity type the tip requires. Do not invent new activity types."
                                },
                                "categories": {
                                    "type": "array",
                                    "items": {
                                        "type": "string",
                                        "enum": [
                                             "health", "wellBeing", "reflection", "success", "happiness", "physicalActivity", "focus", "time", "motivation", "performance", "job", "relaxation"
                                        ]
                                    },
                                    "description": "Assign one or more relevant categories. DO not invent new categories. Use only the following categories: 'health', 'wellBeing', 'reflection', 'success', 'happiness', 'physicalActivity', 'focus', 'time', 'motivation', 'performance', 'job', 'relaxation'."
                                },
                                "concerns": {
                                    "type": "array",
                                    "items": {
                                        "type": "string",
                                        "enum": [
                                            "goal-setting", "self-motivation", "self-direction", "self-discipline",
                                            "focus", "mindset", "time management", "procrastination", "stress management",
                                            "mental-health", "work-life balance", "sleep quality"
                                        ]
                                    },
                                    "description": "Assign relevant concerns the tip addresses. Do not invent new concerns."
                                },
                                "daytime": {
                                    "type": "string",
                                    "enum": ["morning", "evening", "evening", "night", "any"],
                                    "description": "Best time of day for tip execution."
                                },
                                "weekdays": {
                                    "type": "string",
                                    "enum": ["workdays", "weekend", "week start", "end of workweek", "public holiday", "any"],
                                    "description": "When the tip is most relevant during the week."
                                },
                                "season": {
                                    "type": "string",
                                    "enum": ["any", "spring", "summer", "autumn", "winter", "holiday season", "summer vacation"],
                                    "description": "Best seasonal context for tip execution."
                                },
                                "weather": {
                                    "type": "string",
                                    "enum": ["indoors", "outdoors", "any"],
                                    "description": "indoor when the tip is best executed inside, outdoor when outside, any when it does not matter."
                                },
                                "is_basic": {
                                    "type": "boolean",
                                    "description": "TRUE if suitable for users with low health literacy."
                                },
                                "is_advanced": {
                                    "type": "boolean",
                                    "description": "TRUE if tip is for users with advanced/high health literacy."
                                },
                                "gender": {
                                    "type": "string",
                                    "enum": ["any", "male", "female"],
                                    "description": "Gender relevance of the tip."
                                }
                            },
                            "required": [
                                "short_desc", "long_desc", "goal", "activity_type", "categories",
                                "concerns", "daytime", "weekdays", "season", "is_outdoor",
                                "is_basic", "is_advanced", "gender"
                            ]
                        }
                    }
                }
            }
        }
    }
]

metadata_tools = [
    {
        "type": "function",
        "function": {
            "name": "extract_metadata",
            "description": "A function that extracts relevant metadata from the paper text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "The title of the paper."
                    },
                    "authors": {
                        "type": "array",
                        "items": {
                            "type": "string"
                        },
                        "description": "List of author's last names of the paper."
                    },
                    "publication_year": {
                        "type": "integer",
                        "description": "The year the paper was published."
                    },
                    "journal": {
                        "type": "string",
                        "description": "The journal where the paper was published."
                    }
                },
                "required": ["title", "authors", "publication_year", "journal"]
            }
        }
    }
]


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
        async with aiofiles.open(p, mode='r', encoding='utf-8', errors='replace') as f:
            instruction_text = await f.read()
    except FileNotFoundError as e:
        raise FileNotFoundError(f"File not found: {e}")
    except PermissionError as e:
        raise PermissionError(f"Permission for instruction denied: {e}")
    except Exception as e:
        raise Exception(f"Unexpected error occured while trying to open instructions file: {e}") from e    

    # completion
    try:
        logger.info("Processing input text...")
        response = await acompletion(
            model=modelname,
            messages=[
                {'role': 'system', 'content': instruction_text},
                {'role': 'user', 'content': f'Extract recommendations out of this paper: {input_text}'}
            ],
            tools=generator_tools,
            # Not yet tested in detail (TODO), but th assumption is:
            # set top_p low to get more accurate results and prevent from getting too many (redundant) recommendations and hallucinations
            # keep temperature high to get more creative expressions, but not too high to prevent from deviating too much from the input text
            temperature=0.7,
            top_p=0.1
        )
    except KeyError as e:
        raise KeyError(f"Keyerror: {e}")
    except APIError as e:
        raise APIError(f"API error: {e}")
    except Exception as e:
        raise Exception(f"Unexpected error: {e}") from e

    # extract completion and create output dictionary
    output = response.to_dict()
    # to keep track of used instruction file
    output["instruction"] = Path(instruction_file).stem
    output["output"] = [json.loads(c.function.arguments)
                        for c in response.choices[0].message.tool_calls]

    logger.info(f"{len(output['output'])} recommendations generated successfully.")
    return output

async def async_extract_metadata(input_text: str) -> dict:
    
    modelname = os.getenv("METADATA_EXTRACTION_MODEL")

    if not modelname:
        raise ValueError("METADATA_EXTRACTION_MODEL is not set.") 

    # completion
    try:
        logger.info("Processing input text for metadata extraction...")
        response = await acompletion(
            model=modelname,
            messages=[
                {'role': 'system', 'content': "You are an expert at extracting metadata from scientific papers. Only give answers when you are sure they are correct. If the information is not present in the text, respond with 'unknown' or 0."},
                {'role': 'user', 'content': f'Extract metadata out of this paper: {input_text}'}
            ],
            tools=metadata_tools,
            temperature=0.0,
            top_p=0.1
        )
    except KeyError as e:
        raise KeyError(f"Keyerror: {e}")
    except APIError as e:
        raise APIError(f"API error: {e}")
    except Exception as e:
        raise Exception(f"Unexpected error: {e}") from e

    # extract completion and create output dictionary
    output = response.to_dict()
    # to keep track of used instruction file
    output["output"] = [json.loads(c.function.arguments)
                        for c in response.choices[0].message.tool_calls]

    logger.info("Metadata extracted successfully.")
    return output