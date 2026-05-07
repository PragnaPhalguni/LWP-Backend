import os
import uuid
import json
import httpx
from pathlib import Path
from dotenv import load_dotenv

from app.lwp_interactive.cloudinary_service import upload_audio_to_cloudinary

load_dotenv(dotenv_path=Path(__file__).parent / ".env")

DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
PROMPT_SPEECH_API_URL = "https://backend.promptmatrix.ai/envurl/pms/187/dev/"
API_KEY = os.getenv("PMS_API_KEY_SPEECH")


# ---------- Structured Output Schema ----------
struct_out_speech = """
class SpeechOutput(BaseModel):
    speech_text: str
"""


# ---------- LLM Speech Text Generator ----------
async def generate_speech_text_from_llm(
    step_heading: str,
    step_text: str,
    explanation: str
) -> str:
    if not API_KEY:
        raise ValueError("PMS_API_KEY_SPEECH environment variable is not set")

    payload = {
        "step_heading": step_heading,
        "step_text": step_text,
        "explanation": explanation,
        "structured_output": struct_out_speech,
    }

    headers = {"PMS-API-Key": API_KEY}

    async with httpx.AsyncClient() as client:
        response = await client.post(
            PROMPT_SPEECH_API_URL,
            data=payload,
            headers=headers,
            timeout=600
        )

    if response.status_code != 200:
        raise Exception(f"LLM API error [{response.status_code}]: {response.text}")

    raw = response.json()
    output_raw = raw.get("Output")

    if isinstance(output_raw, str):
        data = json.loads(output_raw)
    else:
        data = output_raw

    speech_text = data.get("speech_text", "").strip()

    if not speech_text:
        raise Exception("LLM returned empty speech_text")

    return speech_text


# ---------- Deepgram TTS ----------
async def generate_audio_file(text: str) -> str:
    url = "https://api.deepgram.com/v1/speak?model=aura-asteria-en"

    headers = {
        "Authorization": f"Token {DEEPGRAM_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {"text": text}
    file_path = f"temp_audio_{uuid.uuid4()}.mp3"

    async with httpx.AsyncClient() as client:
        res = await client.post(url, headers=headers, json=payload)

        if res.status_code != 200:
            raise Exception(f"Deepgram error: {res.text}")

        with open(file_path, "wb") as f:
            f.write(res.content)

    return file_path


# ---------- Cleanup ----------
def delete_local_file(path: str):
    if Path(path).exists():
        Path(path).unlink()


# ---------- Main Orchestrator ----------
async def generate_audio_pipeline(
    step_heading: str,
    step_text: str,
    explanation: str,
    topic_id: str,
    step_number: int
):
    # 1. Generate beginner-friendly speech text via LLM
    speech_text = await generate_speech_text_from_llm(
        step_heading=step_heading,
        step_text=step_text,
        explanation=explanation
    )

    # 2. Generate audio file via Deepgram TTS
    audio_path = await generate_audio_file(speech_text)

    # 3. Upload to Cloudinary
    upload_result = upload_audio_to_cloudinary(
        file_path=audio_path,
        public_id=f"topic_{topic_id}_step_{step_number}_audio"
    )

    # 4. Cleanup temp file
    delete_local_file(audio_path)

    return {
        "audio_url": upload_result["secure_url"],   # for frontend
        "audio_key": upload_result["public_id"],    # for DB
        "speak_line": speech_text
    }