import httpx
import os
import json
import base64
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(dotenv_path=Path(__file__).parent / ".env")

API_URL = "https://backend.promptmatrix.ai/envurl/pms/183/dev4/"
API_KEY = os.getenv("PMS_API_KEY")

OUTPUT_DIR = Path("generated_interactive_steps")
OUTPUT_DIR.mkdir(exist_ok=True)


struct_out = """

class StepQuestion(BaseModel):
    question: str
    correct_answer: str
    explanation: str

class StepVisual(BaseModel):
    step_number: int
    step_heading: str
    step_text: str
    html: str   # Complete HTML structure only, NO <style> or <script> tags, NO SVG
    css: str    # Complete CSS styling string
    js: str     # Complete JavaScript interactivity string
    question: StepQuestion
"""


def encode_file(path: str) -> str:
    try:
        return base64.b64encode(Path(path).read_text(encoding="utf-8").encode()).decode()
    except:
        return ""


async def generate_interactive_step_visual(topic_data, step, previous_steps=None, context_text="", context_image=""):
    if not API_KEY:
        raise ValueError("PMS_API_KEY not set")

    previous_steps = previous_steps or []

    previous_steps_text = "\n".join([
        f"Step {s['step_number']}: {s['step_heading']} — {s['step_text']}"
        for s in previous_steps
    ]) if previous_steps else "None"

    previous_steps_images = []

    for s in previous_steps:
        html_path = s.get("html_path")
        if html_path and Path(html_path).exists():
            b64 = encode_file(html_path)
            if b64:
                previous_steps_images.append(b64)

    payload = {
        "topic_name": topic_data["topic_name"],
        "subject_name": topic_data["subject_name"],
        "class_name": topic_data["class_name"],
        "board_name": topic_data["board_name"],
        "context_text": context_text,
        "context_image": context_image,
        "step_number": str(step["step_number"]),
        "step_heading": step["step_heading"],
        "step_text": step["step_text"],
        "previous_steps_text": previous_steps_text,
        "previous_steps_images": json.dumps(previous_steps_images),
        "structured_output": struct_out
    }

    headers = {"PMS-API-Key": API_KEY}

    async with httpx.AsyncClient() as client:
        response = await client.post(API_URL, data=payload, headers=headers, timeout=180)

    raw = response.json()
    output = raw.get("Output")
    data = json.loads(output) if isinstance(output, str) else output

    html_code = data.get("html", "")
    css_code = data.get("css", "")
    js_code = data.get("js", "")
    question_data = data.get("question", {})

    filename = f"step_{step['step_number']}_{step['step_heading'].replace(' ', '_').lower()}.html"
    filepath = OUTPUT_DIR / filename
    full_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
        <meta charset="UTF-8">
        <style>
        {css_code}
        </style>
        </head>

        <body>

        {html_code}

        <script>
        {js_code}
        </script>

        </body>
        </html>
        """

    filepath.write_text(full_html, encoding="utf-8")
    

    return {
        "step_number": step["step_number"],
        "step_heading": step["step_heading"],
        "step_text": step["step_text"],
        "html_path": str(filepath),
        "html": html_code,
        "css": css_code,
        "js": js_code,
        "question": {
            "question": question_data.get("question", ""),
            "options": question_data.get("options", {}),
            "correct_answer": question_data.get("correct_answer", ""),
            "explanation": question_data.get("explanation", "")
        }
    }


async def generate_all_step_visuals(topic_data, steps, context_text="", context_image=""):
    results = []
    completed = []

    for step in steps:
        result = await generate_interactive_step_visual(
            topic_data,
            step,
            previous_steps=completed,
            context_text=context_text,
            context_image=context_image
        )

        if result:
            results.append(result)
            completed.append({
                "step_number": step["step_number"],
                "step_heading": step["step_heading"],
                "step_text": step["step_text"],
                "html_path": result.get("html_path")
            })

    return results