import httpx
import os
import json
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

PROMPT_STEP_API_URL = "https://backend.promptmatrix.ai/envurl/pms/181/dev3/"
API_KEY = os.getenv("PMS_API_KEY")


# =========================
# 📦 Structured Output Model
# =========================

struct_out_steps = """
class StepItem(BaseModel):
    step_number: int
    step_heading: str
    step_text: str

class StepStructure(BaseModel):
    step_count: int
    step_datatype: str
    steps: list[StepItem]
"""


# =========================
# 🧠 STEP GENERATION
# =========================

async def generate_steps(
    topic_data,
    context_text: str = None,
    image_urls: list = None
):

    if not API_KEY:
        raise ValueError("PMS_API_KEY environment variable is not set")

    image_urls = image_urls or []

    payload = {
        "topic_name": topic_data["topic_name"],
        "subject_name": topic_data["subject_name"],
        "class_name": topic_data["class_name"],
        "board_name": topic_data["board_name"],
        "context": context_text or "",
        "images": json.dumps(image_urls),
        "structured_output": struct_out_steps
    }

    headers = {"PMS-API-Key": API_KEY}

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                PROMPT_STEP_API_URL,
                data=payload,
                headers=headers,
                timeout=120
            )

        if response.status_code != 200:
            print("❌ API Status:", response.status_code)
            print("❌ API Response:", response.text)
            return []

        raw = response.json()
        output_raw = raw.get("Output")

        if isinstance(output_raw, str):
            data = json.loads(output_raw)
        else:
            data = output_raw

        print("🔥 RAW DATA:", data)

        if not isinstance(data, dict):
            return []

        datatype = data.get("step_datatype", "ordered_steps")

        # ✅ New format: steps list
        steps_raw = data.get("steps")

        if steps_raw:
            if isinstance(steps_raw, str):
                try:
                    steps_raw = json.loads(steps_raw)
                except json.JSONDecodeError:
                    return []

            if isinstance(steps_raw, list):
                generated_steps = [
                    {
                        "step_number": step.get("step_number", i + 1),
                        "step_heading": step.get("step_heading", ""),
                        "step_text": step.get("step_text", "").strip(),
                        "step_datatype": datatype
                    }
                    for i, step in enumerate(steps_raw)
                    if step.get("step_text")   # skip empty steps
                ]

                print("🔥 Generated steps:", generated_steps)
                return generated_steps

        print("❌ No steps list found in response")
        return []

    except Exception as e:
        print("❌ Step generation failed:", str(e))
        return []