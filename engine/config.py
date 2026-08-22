import os
from dotenv import load_dotenv

load_dotenv()

ASSISTANT_NAME = "jarvis"
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# Preferred IDE: "vscode", "cursor", or "antigravity"
PREFERRED_IDE = os.environ.get("PREFERRED_IDE", "vscode")