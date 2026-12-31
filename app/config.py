# Loads settings (like the OpenAI API key) from the .env file.
import os

from dotenv import load_dotenv

# Read the .env file and put its values into environment variables.
load_dotenv()

# Your secret OpenAI key. Empty string if it is missing from .env.
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Which OpenAI model to use. Falls back to a cheap default if not set.
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4o-mini")

# How much to log: DEBUG, INFO, WARNING or ERROR.
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
