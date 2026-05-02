import httpx
import os
import json
import re
import base64
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(dotenv_path=Path(__file__).parent / ".env")

PROMPT_SVG_API_URL = "https://backend.promptmatrix.ai/envurl/pms/182/dev2/"
API_KEY = os.getenv("PMS_API_KEY")

IMAGES_DIR = Path("generated_svg_images")
IMAGES_DIR.mkdir(exist_ok=True)


# =========================
# 📦 Structured Output Model
# =========================

struct_out_svg = """
class QuestionOption(BaseModel):
    A: str
    B: str
    C: str
    D: str

class StepQuestion(BaseModel):
    question: str
    options: QuestionOption
    correct_answer: str
    explanation: str

class StepVisual(BaseModel):
    step_number: int
    step_heading: str
    step_text: str
    svg: str
    question: StepQuestion
"""


# =========================
# 🧹 SVG CLEANER
# =========================

def extract_clean_svg(raw_svg: str) -> str:
    if not raw_svg:
        return ""

    raw_svg = re.sub(r"```[\w]*\n?", "", raw_svg).strip()
    raw_svg = raw_svg.replace("```", "").strip()

    svg_start = raw_svg.find("<svg")
    svg_end = raw_svg.find("</svg>")

    if svg_start != -1 and svg_end != -1:
        return raw_svg[svg_start:svg_end + len("</svg>")].strip()

    print("❌ Could not find <svg> tags in:", raw_svg[:300])
    return ""


# =========================
# 🖼️ SVG FILE → BASE64
# =========================

def svg_file_to_base64(svg_path: str) -> str:
    try:
        svg_content = Path(svg_path).read_text(encoding="utf-8")
        encoded = base64.b64encode(svg_content.encode("utf-8")).decode("utf-8")
        return encoded
    except Exception as e:
        print(f"❌ Failed to read/encode SVG file {svg_path}:", str(e))
        return ""


# =========================
# 🎨 SVG + QUESTION GENERATION
# =========================

async def generate_step_visual(
    topic_data: dict,
    step: dict,
    previous_steps: list = None,
    context_text: str = "",
    context_image: str = ""
):
    if not API_KEY:
        raise ValueError("PMS_API_KEY is not set")

    previous_steps = previous_steps or []

    # ✅ Previous steps text — step number, heading, text
    previous_steps_text = "\n".join([
        f"Step {s['step_number']}: {s['step_heading']} — {s['step_text']}"
        for s in previous_steps
    ]) if previous_steps else "None — this is the first step."

    # ✅ Previous steps images — fetch from saved local SVG paths and encode to base64
    previous_steps_images = []
    for s in previous_steps:
        svg_path = s.get("svg_path")
        if svg_path and Path(svg_path).exists():
            b64 = svg_file_to_base64(svg_path)
            if b64:
                previous_steps_images.append(b64)
                print(f"✅ Loaded previous step image: {svg_path}")
            else:
                print(f"⚠️ Could not encode image for step {s['step_number']}")
        else:
            print(f"⚠️ No saved image found for step {s['step_number']}")

    payload = {
        "topic_name": topic_data["topic_name"],
        "subject_name": topic_data["subject_name"],
        "class_name": topic_data["class_name"],
        "board_name": topic_data["board_name"],
        "context_text": context_text or "",
        "context_image": context_image or "",
        "step_number": str(step["step_number"]),
        "step_heading": step["step_heading"],
        "step_text": step["step_text"],
        "previous_steps_text": previous_steps_text,
        "previous_steps_images": json.dumps(previous_steps_images),  # list of base64 strings
        "structured_output": struct_out_svg
    }

    headers = {"PMS-API-Key": API_KEY}

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                PROMPT_SVG_API_URL,
                data=payload,
                headers=headers,
                timeout=180
            )

        if response.status_code != 200:
            print(f"❌ API Error {response.status_code}:", response.text)
            return None

        raw = response.json()
        output_raw = raw.get("Output")

        if isinstance(output_raw, str):
            data = json.loads(output_raw)
        else:
            data = output_raw

        print(f"🔥 RAW VISUAL DATA (step {step['step_number']}):", data)

        if not isinstance(data, dict):
            print("❌ Unexpected response format")
            return None

        # ✅ Extract and clean SVG
        raw_svg = data.get("svg", "")
        svg_code = extract_clean_svg(raw_svg)

        print(f"🔥 CLEANED SVG (step {step['step_number']}):", svg_code[:200])

        question_data = data.get("question", {})

        # ✅ Save SVG to local file
        if svg_code:
            filename = f"step_{step['step_number']}_{step['step_heading'].replace(' ', '_').lower()}.svg"
            filepath = IMAGES_DIR / filename
            filepath.write_text(svg_code, encoding="utf-8")
            print(f"✅ SVG saved: {filepath}")
        else:
            print(f"❌ No valid SVG for step {step['step_number']}")
            filepath = None

        return {
            "step_number": step["step_number"],
            "step_heading": step["step_heading"],
            "step_text": step["step_text"],
            "svg_path": str(filepath) if filepath else None,
            "svg": svg_code,
            "question": {
                "question": question_data.get("question", ""),
                "options": question_data.get("options", {}),
                "correct_answer": question_data.get("correct_answer", ""),
                "explanation": question_data.get("explanation", "")
            }
        }

    except Exception as e:
        print(f"❌ Visual generation failed for step {step['step_number']}:", str(e))
        return None


# =========================
# 🔄 GENERATE ALL STEPS
# =========================

async def generate_all_step_visuals(
    topic_data: dict,
    steps: list,
    context_text: str = "",
    context_image: str = ""
):
    all_visuals = []
    completed_steps = []

    for step in steps:
        print(f"\n🎨 Generating visual for step {step['step_number']}: {step['step_heading']}")

        result = await generate_step_visual(
            topic_data=topic_data,
            step=step,
            previous_steps=completed_steps,
            context_text=context_text,
            context_image=context_image
        )

        if result:
            all_visuals.append(result)
            # ✅ Pass svg_path forward so next step can fetch the image
            completed_steps.append({
                "step_number": step["step_number"],
                "step_heading": step["step_heading"],
                "step_text": step["step_text"],
                "svg_path": result.get("svg_path")
            })
        else:
            print(f"⚠️ Skipped step {step['step_number']} due to generation failure")

    print(f"\n✅ Total visuals generated: {len(all_visuals)}")
    return all_visuals