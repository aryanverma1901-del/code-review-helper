# Small helper for talking to the OpenAI model.
import logging
import time
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel

from app import config

logger = logging.getLogger(__name__)

# "T" stands for "any Pydantic model". It lets the function return the same
# type you pass in (pass ReviewReport, get a ReviewReport back).
T = TypeVar("T", bound=BaseModel)


def ask_llm(system_prompt: str, user_prompt: str, output_model: type[T]) -> T:
    """Ask the model a question and get the answer as a Pydantic object.

    OpenAI "structured output" forces the model to reply with JSON that
    matches output_model exactly, so we never have to parse text by hand.
    Any OpenAI problem (bad key, network, rate limit) raises openai.OpenAIError.
    """
    client = OpenAI(api_key=config.OPENAI_API_KEY)

    start = time.perf_counter()
    response = client.responses.parse(
        model=config.MODEL_NAME,
        instructions=system_prompt,  # tells the model how to behave
        input=user_prompt,  # the actual question / code
        text_format=output_model,  # the shape the answer must have
    )
    logger.info(
        "LLM call (%s, %s) took %.1fs",
        config.MODEL_NAME,
        output_model.__name__,
        time.perf_counter() - start,
    )

    # output_parsed is None if the model refused to answer.
    if response.output_parsed is None:
        raise RuntimeError("The model did not return a valid answer.")
    return response.output_parsed
