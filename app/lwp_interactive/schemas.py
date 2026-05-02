# schemas.py
from pydantic import BaseModel
from typing import Optional
from uuid import UUID


# ─── TOPIC ────────────────────────────────────────────────────────────────────

class TopicCreate(BaseModel):
    topic_name: str
    subject_name: str
    class_: str
    board: str
    description: Optional[str] = None

class TopicUpdate(BaseModel):
    topic_name: Optional[str] = None
    subject_name: Optional[str] = None
    class_: Optional[str] = None
    board: Optional[str] = None
    description: Optional[str] = None

class TopicResponse(BaseModel):
    id: UUID
    topic_name: str
    subject_name: str
    class_: str
    board: str
    description: Optional[str] = None

    class Config:
        from_attributes = True


# ─── CONTEXT ──────────────────────────────────────────────────────────────────

class ContextCreate(BaseModel):
    generated_context: Optional[str] = None
    image_key: Optional[str] = None
    image_description: Optional[str] = None
    topic_id: UUID

class ContextUpdate(BaseModel):
    generated_context: Optional[str] = None
    image_key: Optional[str] = None
    image_description: Optional[str] = None

class ContextResponse(BaseModel):
    id: UUID
    generated_context: Optional[str] = None
    image_key: Optional[str] = None
    image_description: Optional[str] = None
    topic_id: UUID

    class Config:
        from_attributes = True


# ─── STEP ─────────────────────────────────────────────────────────────────────

class StepCreate(BaseModel):
    step_count: int
    step_data: Optional[str] = None
    step_datatype: Optional[str] = None
    topic_id: UUID
    context_id: UUID

class StepUpdate(BaseModel):
    step_count: Optional[int] = None
    step_data: Optional[str] = None
    step_datatype: Optional[str] = None

class StepResponse(BaseModel):
    id: UUID
    step_count: int
    step_data: Optional[str] = None
    step_heading: str | None
    step_datatype: Optional[str] = None
    topic_id: UUID
    context_id: UUID

    class Config:
        from_attributes = True


# ─── ACTIVITY ─────────────────────────────────────────────────────────────────

class ActivityCreate(BaseModel):
    type: Optional[str] = None
    topic_id: UUID

class ActivityUpdate(BaseModel):
    type: Optional[str] = None

class ActivityResponse(BaseModel):
    id: UUID
    type: Optional[str] = None
    topic_id: UUID

    class Config:
        from_attributes = True


# ─── SCREEN DATA ──────────────────────────────────────────────────────────────

class ScreenDataCreate(BaseModel):
    question: Optional[str] = None
    options: Optional[dict] = None
    image_url: Optional[str] = None
    builder_id: UUID

class ScreenDataUpdate(BaseModel):
    question: Optional[str] = None
    options: Optional[dict] = None
    image_url: Optional[str] = None

class ScreenDataResponse(BaseModel):
    id: UUID
    question: Optional[str] = None
    options: Optional[dict] = None
    image_url: Optional[str] = None
    builder_id: UUID

    class Config:
        from_attributes = True