import os
from dotenv import load_dotenv

# Run initialization prior to any execution threads running inside the folder
load_dotenv()

# Default LangSmith project when tracing is explicitly enabled by the environment
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
os.environ.setdefault("LANGCHAIN_PROJECT", "moka-assistant-testing")