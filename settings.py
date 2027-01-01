# Finds the keys and other private values.
import os
from pathlib import Path

from dotenv import dotenv_values

FOLDER = Path(__file__).parent

# Render sets a value called RENDER, so this is True online and False on your own computer.
ONLINE = "RENDER" in os.environ


# On your computer the values are in the .env file. Online there is no .env file,
# so they come from the environment variables you type into Render's settings.
def get(name):
    return dotenv_values(FOLDER / ".env", encoding="utf-8-sig").get(name) or os.environ.get(name)
