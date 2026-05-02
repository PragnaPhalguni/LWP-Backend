import httpx
import os
import json
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

PROMPT_CONTEXT_API_URL = "https://backend.promptmatrix.ai/envurl/pms/179/dev1/"
API_KEY = os.getenv("PMS_API_KEY")


# =========================
# 📦 Structured Output Model (GLOBAL)
# =========================

struct_out = """
class ContextStructure(BaseModel):
    context: str
"""


# =========================
# 🧠 CONTEXT GENERATION
# =========================

async def generate_context_text(topic_data):

    if not API_KEY:
        raise ValueError("PMS_API_KEY environment variable is not set")

    payload = {
        "topic_name": topic_data["topic_name"],
        "subject_name": topic_data["subject_name"],
        "class_name": topic_data["class_name"],
        "board_name": topic_data["board_name"],
        "structured_output": struct_out
    }

    headers = {
        "PMS-API-Key": API_KEY
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                PROMPT_CONTEXT_API_URL,
                data=payload,
                headers=headers,
                timeout=600
            )

        response.raise_for_status()

        raw = response.json()
        output_raw = raw.get("Output")

        if isinstance(output_raw, str):
            data = json.loads(output_raw)
        else:
            data = output_raw

        # 🎯 Return only the context string
        return data.get("context")

    except Exception as e:
        return None