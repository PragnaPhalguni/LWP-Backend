from fastapi import APIRouter, Depends, HTTPException,UploadFile, File,Body
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from typing import Optional
from app.db.config import get_db
from app.lwp_interactive.models import Topic, Context, Step,ScreenData,Activity, TopicXML
from app.lwp_interactive.context_service import generate_context_text
from sqlalchemy import select, delete
from app.lwp_interactive.cloudinary_service import upload_image_to_cloudinary, upload_generated_image_to_cloudinary,upload_interactive_image_to_cloudinary
from app.lwp_interactive.crud import ContextCRUD
import os
import cloudinary
import tempfile
from app.lwp_interactive.step_generator_service import generate_steps
from typing import List
from app.lwp_interactive.svg_image_generator import generate_step_visual
from app.lwp_interactive.interactive_svg_generatoe import generate_interactive_step_visual
from app.lwp_interactive.preview_service import save_step_to_xml
from fastapi.responses import Response
from app.lwp_interactive.schemas import (
    TopicCreate, TopicUpdate, TopicResponse,
    ContextCreate, ContextUpdate, ContextResponse,
    StepCreate, StepUpdate, StepResponse,
    ActivityCreate, ActivityUpdate, ActivityResponse,
    ScreenDataCreate, ScreenDataUpdate, ScreenDataResponse,
)
from pathlib import Path
from app.lwp_interactive.crud import (
    topic_crud, context_crud, step_crud, activity_crud, screen_data_crud
)
def delete_local_svg(svg_path: str):
    try:
        path = Path(svg_path)
        if path.exists():
            path.unlink()
            print(f"✅ Deleted local file: {svg_path}")
        else:
            print(f"⚠️ File not found for deletion: {svg_path}")
    except Exception as e:
        print(f"❌ Failed to delete local file {svg_path}:", str(e))

router = APIRouter() 
context_crud = ContextCRUD(Context)
# ─── TOPICS ───────────────────────────────────────────────────────────────────

@router.post("/topics", response_model=TopicResponse, tags=["Topics"])
async def create_topic(payload: TopicCreate, db: AsyncSession = Depends(get_db)):
    return await topic_crud.create(db, payload.model_dump())

@router.get("/topics", response_model=list[TopicResponse], tags=["Topics"])
async def get_topics(
    skip: int = 0,
    limit: int = 100,
    board: Optional[str] = None,
    subject_name: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    filters = {}
    if board:
        filters["board"] = board
    if subject_name:
        filters["subject_name"] = subject_name
    return await topic_crud.get_all(db, skip=skip, limit=limit, filters=filters or None)

@router.get("/topics/{topic_id}", response_model=TopicResponse, tags=["Topics"])
async def get_topic(topic_id: UUID, db: AsyncSession = Depends(get_db)):
    obj = await topic_crud.get_by_id(db, topic_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Topic not found")
    return obj

@router.patch("/topics/{topic_id}", response_model=TopicResponse, tags=["Topics"])
async def update_topic(topic_id: UUID, payload: TopicUpdate, db: AsyncSession = Depends(get_db)):
    obj = await topic_crud.update(db, topic_id, payload.model_dump(exclude_none=True))
    if not obj:
        raise HTTPException(status_code=404, detail="Topic not found")
    return obj

@router.delete("/topics/{topic_id}", tags=["Topics"])
async def delete_topic(topic_id: UUID, db: AsyncSession = Depends(get_db)):
    deleted = await topic_crud.delete(db, topic_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Topic not found")
    return {"message": "Topic deleted successfully"}


# ─── CONTEXTS ─────────────────────────────────────────────────────────────────

@router.post("/pms-context-generate/{topic_id}")
async def generate_and_save_context(
    topic_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    # 🔹 Step 1 — Get Topic
    result = await db.execute(select(Topic).where(Topic.id == topic_id))
    topic = result.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    # 🔹 Step 2 — Check existing (only to decide create vs update)
    existing_contexts = await context_crud.get_by_topic(db, topic_id=topic_id)

    # 🔹 Step 3 — Prepare topic data
    topic_data = {
        "topic_name": topic.topic_name,
        "subject_name": topic.subject_name,
        "class_name": topic.class_,
        "board_name": topic.board
    }

    # 🔹 Step 4 — Always generate fresh context
    generated_context = await generate_context_text(topic_data)
    if not generated_context:
        raise HTTPException(status_code=500, detail="Context generation failed")

    # 🔹 Step 5 — Save or Update
    if existing_contexts:
        updated_context = await context_crud.update(
            db, existing_contexts[0].id, {"generated_context": generated_context}
        )
        context_id = updated_context.id
    else:
        new_context = await context_crud.create(
            db, {"generated_context": generated_context, "topic_id": topic_id}
        )
        context_id = new_context.id

    return {
        "topic_id": topic_id,
        "context_id": context_id,
        "context": generated_context,
        "regenerated": True
    }

@router.post("/context-images/{topic_id}")
async def upload_context_images(
    topic_id: UUID,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db)
):

    # 🔹 Get Topic
    result = await db.execute(
        select(Topic).where(Topic.id == topic_id)
    )
    topic = result.scalar_one_or_none()

    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    saved_images = []

    # 🔹 Process each uploaded file
    for file in files:

        # create temp file
        suffix = os.path.splitext(file.filename)[-1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await file.read())
            tmp_path = tmp.name

        public_id = f"{topic.topic_name}_{file.filename}"

        # 🔹 Upload to Cloudinary
        cloud_url = upload_image_to_cloudinary(
            tmp_path,
            public_id
        )

        # 🔹 Save in DB
        new_context = Context(
            topic_id=topic.id,
            image_key=cloud_url,
            image_description=file.filename
        )

        db.add(new_context)

        saved_images.append({
            "image_url": cloud_url,
            "filename": file.filename
        })

        # 🔹 cleanup local file
        try:
            os.remove(tmp_path)
        except Exception as e:
            print(f"Temp delete failed: {e}")

    await db.commit()

    return {
        "topic_id": str(topic.id),
        "images": saved_images
    }

@router.get("/context/{topic_id}")
async def get_context_for_frontend(
    topic_id: UUID,
    db: AsyncSession = Depends(get_db)
):

    result = await db.execute(
        select(Context).where(
            Context.topic_id == topic_id
        )
    )

    contexts = result.scalars().all()

    if not contexts:
        raise HTTPException(
            status_code=404,
            detail="Context not found"
        )
    context_text = None
    images = []

    for ctx in contexts:

        if ctx.generated_context:
            context_text = ctx.generated_context

        if ctx.image_key:
            images.append({
                "image_url": ctx.image_key,
                "caption": ctx.image_description
            })

    return {
        "topic_id": topic_id,
        "context": context_text,
    }

@router.get("/context/{topic_id}/images")
async def get_topic_images(
    topic_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Context).where(Context.topic_id == topic_id)
    )

    contexts = result.scalars().all()

    if not contexts:
        return {
            "topic_id": str(topic_id),
            "images": []
        }

    images = [
        {
            "context_id": str(ctx.id),
            "image_url": ctx.image_key,
            "caption": ctx.image_description
        }
        for ctx in contexts
        if ctx.image_key
    ]

    return {
        "topic_id": str(topic_id),
        "images": images
    }

@router.delete("/context/delete-image/{context_id}") 
async def delete_context_image(
    context_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    #  Fetch Context
    result = await db.execute(
        select(Context).where(Context.id == context_id)
    )

    context_obj = result.scalar_one_or_none()

    if not context_obj:
        raise HTTPException(
            status_code=404,
            detail="Context not found"
        )

    image_key = context_obj.image_key

    if not image_key:
        raise HTTPException(
            status_code=404,
            detail="No image found for this context"
        )

    #  Delete from Cloudinary
    try:
        cloudinary.uploader.destroy(
            image_key,
            resource_type="image"
        )

        print(f"✅ Deleted image: {image_key}")

    except Exception as e:
        print(f"❌ Cloudinary deletion failed: {str(e)}")

    # 🔹 Remove image_key from DB
    context_obj.image_key = None
    await db.commit()

    return {
        "context_id": str(context_id),
        "deleted_image_key": image_key,
        "message": "Context image deleted successfully"
    }

# ─── STEPS ────────────────────────────────────────────────────────────────────
@router.post("/steps/generate/{topic_id}/")
async def generate_and_save_steps(
    topic_id: UUID,
    db: AsyncSession = Depends(get_db)
):

    # 🔹 Step 1: Get Topic
    result = await db.execute(
        select(Topic).where(Topic.id == topic_id)
    )
    topic = result.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    # 🔹 Step 2: Get Context
    context_result = await db.execute(
        select(Context).where(Context.topic_id == topic_id)
    )
    context_obj = context_result.scalars().first()
    context_id = context_obj.id if context_obj else None
    context_text = context_obj.generated_context if context_obj else ""
    image_key = context_obj.image_key if context_obj else None

    # 🔴 Step 3: Delete existing steps (if any)
    await db.execute(
        delete(Step).where(Step.topic_id == topic_id)
    )

    # 🔹 Step 4: Prepare topic payload
    topic_data = {
        "topic_name": topic.topic_name,
        "subject_name": topic.subject_name,
        "class_name": topic.class_,
        "board_name": topic.board
    }

    # 🔹 Step 5: Generate steps
    steps = await generate_steps(
        topic_data=topic_data,
        context_text=context_text,
        image_urls=[image_key] if image_key else [],
    )

    print("🔥 Generated steps:", steps)

    if not steps:
        raise HTTPException(status_code=422, detail="No steps generated")

    # 🔹 Step 6: Save new steps
    saved_steps = []
    for step in steps:
        db.add(Step(
            topic_id=topic_id,
            context_id=context_id,
            step_count=step["step_number"],
            step_heading=step.get("step_heading", ""),
            step_data=step["step_text"],
            step_datatype=step["step_datatype"],
        ))
        saved_steps.append({
            "step_number": step["step_number"],
            "step_heading": step.get("step_heading", ""),
            "step_text": step["step_text"],
            "step_datatype": step["step_datatype"]
        })

    # 🔹 Step 8: Commit
    await db.commit()

    return {
        "topic_id": str(topic_id),
        "message": "Steps generated/regenerated successfully",
        "total_saved": len(saved_steps),
        "steps": saved_steps
    }

@router.get("/steps/{topic_id}", response_model=List[StepResponse])
async def get_steps_by_topic_id(
    topic_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Step)
        .where(Step.topic_id == topic_id)
        .order_by(Step.step_count)
    )

    steps = result.scalars().all()

    if not steps:
        raise HTTPException(
            status_code=404,
            detail="No steps found for this topic"
        )

    return steps

@router.patch(
    "/steps/{step_id}",
    response_model=StepResponse,
    tags=["Steps"]
)
async def update_step(
    step_id: UUID,
    payload: StepUpdate,
    db: AsyncSession = Depends(get_db)
):
    obj = await step_crud.update(
        db,
        step_id,
        payload.model_dump(exclude_none=True)
    )

    if not obj:
        raise HTTPException(
            status_code=404,
            detail="Step not found"
        )

    return obj

@router.delete(
    "/steps/{step_id}",
    tags=["Steps"]
)
async def delete_step(
    step_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    deleted = await step_crud.delete(db, step_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Step not found"
        )

    return {
        "message": "Step deleted successfully",
        "step_id": str(step_id)
    }

# ─── ACTIVITIES ───────────────────────────────────────────────────────────────

@router.post("/activity/generate-visual/{topic_id}/{step_number}/{mode}")
async def generate_step_visual_by_number(
    topic_id: UUID,
    step_number: int,
     mode: str, 
    db: AsyncSession = Depends(get_db)
):
    topic_result = await db.execute(
        select(Topic).where(Topic.id == topic_id)
    )

    topic = topic_result.scalar_one_or_none()

    if not topic:
        raise HTTPException(
            status_code=404,
            detail="Topic not found"
        )

    context_result = await db.execute(
        select(Context).where(
            Context.topic_id == topic_id
        )
    )

    contexts = context_result.scalars().all()

    context_text = " ".join(
        ctx.generated_context or ""
        for ctx in contexts
    )

    context_images = [
        ctx.image_key
        for ctx in contexts
        if ctx.image_key
    ]

    step_result = await db.execute(
        select(Step).where(
            Step.topic_id == topic_id,
            Step.step_count == step_number
        )
    )

    current_step = step_result.scalar_one_or_none()

    if not current_step:
        raise HTTPException(
            status_code=404,
            detail=f"Step {step_number} not found"
        )

    prev_steps_result = await db.execute(
        select(Step)
        .where(
            Step.topic_id == topic_id,
            Step.step_count < step_number
        )
        .order_by(Step.step_count)
    )

    prev_steps = prev_steps_result.scalars().all()

    screen_result = await db.execute(
        select(ScreenData)
        .join(
            Activity,
            ScreenData.builder_id == Activity.id
        )
        .where(
            Activity.topic_id == topic_id
        )
    )

    screens = screen_result.scalars().all()

    screen_map = {}

    for s in screens:

        if s.image_url:

            screen_map[s.step_number] = s.image_url

            print(
                f"Loaded image → Step {s.step_number}"
            )

    previous_steps_with_images = []

    for ps in prev_steps:

        svg_path = screen_map.get(ps.step_count)

        if svg_path:

            print(
                f"✅ Found image for step {ps.step_count}"
            )

        else:
            previous_steps_with_images.append({
            "step_number": ps.step_count,
            "step_heading": ps.step_heading or "",
            "step_text": ps.step_data or "",
            "svg_path": svg_path
        })

    topic_data = {
        "topic_name": topic.topic_name,
        "subject_name": topic.subject_name,
        "class_name": topic.class_,
        "board_name": topic.board
    }

    current_step_data = {
        "step_number": current_step.step_count,
        "step_heading": current_step.step_heading or "",
        "step_text": current_step.step_data or ""
    }

    visual = await generate_step_visual(
        topic_data=topic_data,
        step=current_step_data,
        previous_steps=previous_steps_with_images,
        context_text=context_text,
        context_image=context_images
    )

    if not visual:
        raise HTTPException(
            status_code=422,
            detail=f"Visual generation failed for step {step_number}"
        )

    question_data = visual.get("question", {})
    options_data = question_data.get("options", {})

    svg_path = visual.get("svg_path")

    if svg_path and Path(svg_path).exists():

        cloudinary_url = upload_generated_image_to_cloudinary(
            file_path=svg_path,
            public_id=f"topic_{topic_id}_step_{step_number}"
        )

        delete_local_svg(svg_path)

    activity_result = await db.execute(
        select(Activity)
        .where(Activity.topic_id == topic_id)
        .order_by(Activity.id.desc())
    )

    activity = activity_result.scalars().first()
    # Validate mode
    if mode not in ["options", "interactive"]:
        raise HTTPException(
            status_code=400,
            detail="Mode must be 'options' or 'interactive'"
        )

    # Get activity by topic + mode
    activity_result = await db.execute(
        select(Activity).where(
            Activity.topic_id == topic_id,
            Activity.type == mode
        )
    )

    activity = activity_result.scalars().first()

    # Create if not exists
    if not activity:
        activity = Activity(
            topic_id=topic_id,
            type=mode
        )

        db.add(activity)
        await db.flush()

    existing_screen_result = await db.execute(
        select(ScreenData).where(
            ScreenData.builder_id == activity.id,
            ScreenData.step_number == step_number
        )
    )

    existing_screen = existing_screen_result.scalar_one_or_none()

    if existing_screen:

        await db.delete(existing_screen)

        await db.flush()

    screen = ScreenData(
        builder_id=activity.id,
        step_number=step_number,
        question=question_data.get("question", ""),
        options={
            "A": options_data.get("A", ""),
            "B": options_data.get("B", ""),
            "C": options_data.get("C", ""),
            "D": options_data.get("D", "")
        },
        answer=question_data.get("correct_answer", ""),
        explanation=question_data.get("explanation", ""),
        image_url=cloudinary_url
    )

    db.add(screen)

    await db.commit()
    await save_step_to_xml(
    db=db,
    topic_id=topic_id,
    step_number=step_number,
    mode=mode,
    image_url=cloudinary_url,
    question=question_data.get("question",""),
    explanation=question_data.get("explanation",""),
    options={
        "A": options_data.get("A",""),
        "B": options_data.get("B",""),
        "C": options_data.get("C",""),
        "D": options_data.get("D","")
    },
    answer=question_data.get("correct_answer","") 

)

    return {
        "topic_id": str(topic_id),
        "topic_name": topic.topic_name,
        "activity_id": str(activity.id),
        "step_number": step_number,
        "image_url": cloudinary_url,
        "question": {
            "question": question_data.get("question", ""),
            "options": {
                "A": options_data.get("A", ""),
                "B": options_data.get("B", ""),
                "C": options_data.get("C", ""),
                "D": options_data.get("D", "")
            },
            "correct_answer": question_data.get("correct_answer", ""),
            "explanation": question_data.get("explanation", "")
        }
    }

@router.get("/activity/get-visuals/{topic_id}/{step_number}")
async def get_step_visual(
    topic_id: UUID,
    step_number: int,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Topic).where(Topic.id == topic_id)
    )

    topic = result.scalar_one_or_none()

    if not topic:
        raise HTTPException(404, "Topic not found")

    # OPTIONS activity only
    activity_result = await db.execute(
        select(Activity).where(
            Activity.topic_id == topic_id,
            Activity.type == "options"
        )
    )

    activity = activity_result.scalars().first()

    if not activity:
        raise HTTPException(
            404,
            "No 'options' activity found"
        )

    screen_result = await db.execute(
        select(ScreenData).where(
            ScreenData.builder_id == activity.id,
            ScreenData.step_number == step_number
        )
    )

    screen = screen_result.scalar_one_or_none()

    if not screen:
        raise HTTPException(
            404,
            f"No visual found for step {step_number}"
        )

    return {
        "topic_id": str(topic_id),
        "topic_name": topic.topic_name,
        "mode": "options",
        "step_number": step_number,
        "image_url": screen.image_url,
        "question": {
            "question": screen.question,
            "options": screen.options,
            "correct_answer": screen.answer,
            "explanation": screen.explanation
        }
    }
@router.post("/activity/generate-interactive-visual/{topic_id}/{step_number}/{mode}")
async def generate_step_interactive_visual_by_number(
    topic_id: UUID,
    step_number: int,
    mode: str,
    db: AsyncSession = Depends(get_db)
):
    topic_result = await db.execute(
        select(Topic).where(Topic.id == topic_id)
    )
    topic = topic_result.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    context_result = await db.execute(
        select(Context).where(Context.topic_id == topic_id)
    )
    contexts = context_result.scalars().all()
    context_text = " ".join(ctx.generated_context or "" for ctx in contexts)

    step_result = await db.execute(
        select(Step).where(
            Step.topic_id == topic_id,
            Step.step_count == step_number
        )
    )
    current_step = step_result.scalar_one_or_none()
    if not current_step:
        raise HTTPException(status_code=404, detail=f"Step {step_number} not found")

    prev_steps_result = await db.execute(
        select(Step)
        .where(
            Step.topic_id == topic_id,
            Step.step_count < step_number
        )
        .order_by(Step.step_count)
    )
    prev_steps = prev_steps_result.scalars().all()

    previous_steps_data = [
        {
            "step_number": ps.step_count,
            "step_heading": ps.step_heading or "",
            "step_text": ps.step_data or ""
        }
        for ps in prev_steps
    ]

    topic_data = {
        "topic_name": topic.topic_name,
        "subject_name": topic.subject_name,
        "class_name": topic.class_,
        "board_name": topic.board
    }

    current_step_data = {
        "step_number": current_step.step_count,
        "step_heading": current_step.step_heading or "",
        "step_text": current_step.step_data or ""
    }

    visual = await generate_interactive_step_visual(
        topic_data=topic_data,
        step=current_step_data,
        previous_steps=previous_steps_data,
        context_text=context_text
    )
    html_code = visual.get("html", "")
    css_code = visual.get("css", "")
    js_code = visual.get("js", "")
    question_data = visual.get("question", {})
    options_data = question_data.get("options", {})

    image_url = None
    html_path = visual.get("html_path", "")
    if html_path and Path(html_path).exists():
        public_id = f"topic_{topic_id}_step_{step_number}"
        image_url = upload_interactive_image_to_cloudinary(html_path, public_id)
        Path(html_path).unlink(missing_ok=True)
    

    activity_result = await db.execute(
        select(Activity)
        .where(Activity.topic_id == topic_id)
        .order_by(Activity.id.desc())
    )
    activity = activity_result.scalars().first()
    if mode not in ["options", "interactive"]:
        raise HTTPException(
            status_code=400,
            detail="Mode must be 'options' or 'interactive'"
        )
    if not activity:
        activity = Activity(topic_id=topic_id, type=mode)
        db.add(activity)
        await db.flush()
    else:
        activity.type = mode

    existing_screen_result = await db.execute(
        select(ScreenData).where(
            ScreenData.builder_id == activity.id,
            ScreenData.step_number == step_number
        )
    )
    existing_screen = existing_screen_result.scalar_one_or_none()
    if existing_screen:
        await db.delete(existing_screen)
        await db.flush()

    screen = ScreenData(
        builder_id=activity.id,
        step_number=step_number,
        question=question_data.get("question", ""),
        options={
            "A": options_data.get("A", ""),
            "B": options_data.get("B", ""),
            "C": options_data.get("C", ""),
            "D": options_data.get("D", "")
        },
        answer=question_data.get("correct_answer", ""),
        explanation=question_data.get("explanation", ""),
        image_url=image_url
    )
    db.add(screen)
    await db.commit()
    await save_step_to_xml(
    db=db,
    topic_id=topic_id,
    step_number=step_number,
    mode=mode,
    image_url=image_url,
    question=question_data.get("question",""),
    explanation=question_data.get("explanation",""), 
    options=None
)

    return {
        "topic_id": str(topic_id),
        "topic_name": topic.topic_name,
        "activity_id": str(activity.id),
        "step_number": step_number,
        "html": html_code,
        "css": css_code,
        "js": js_code,
        "image_url": image_url,
        "question": {
            "question": question_data.get("question", ""),
            "correct_answer": question_data.get("correct_answer", ""),
            "explanation": question_data.get("explanation", "")
        }
    }

@router.get("/activity/get-interactive-visual/{topic_id}/{step_number}")
async def get_step_interactive_visual(
    topic_id: UUID,
    step_number: int,
    db: AsyncSession = Depends(get_db)
):
    topic_result = await db.execute(
        select(Topic).where(Topic.id == topic_id)
    )
    topic = topic_result.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    # Fix 1: Remove the stray ScreenData filter — just find the interactive activity
    activity_result = await db.execute(
        select(Activity).where(
            Activity.topic_id == topic_id,
            Activity.type == "interactive",  # was "options" in the log — check your DB
        )
    )
    activity = activity_result.scalars().first()

    if not activity:
        raise HTTPException(
            status_code=404,
            detail="No 'interactive' mode activity found for this topic"
        )

    # Fix 2: Add step_number filter here so scalar_one_or_none() doesn't blow up
    screen_result = await db.execute(
        select(ScreenData).where(
            ScreenData.builder_id == activity.id,
            ScreenData.step_number == step_number,  # <-- this was missing
        )
    )
    screen = screen_result.scalar_one_or_none()
    if not screen:
        raise HTTPException(status_code=404, detail=f"Visual for step {step_number} not found")

    return {
        "topic_id": str(topic_id),
        "topic_name": topic.topic_name,
        "activity_id": str(activity.id),
        "step_number": step_number,
        
        "image_url": screen.image_url or "",
        "question": {
            "question": screen.question or "",
            "options": screen.options or {"A": "", "B": "", "C": "", "D": ""},
            "correct_answer": screen.answer or "",
            "explanation": screen.explanation or ""
        }
    }
# ─── SCREEN DATA ──────────────────────────────────────────────────────────────

@router.post("/screen-data", response_model=ScreenDataResponse, tags=["ScreenData"])
async def create_screen_data(payload: ScreenDataCreate, db: AsyncSession = Depends(get_db)):
    return await screen_data_crud.create(db, payload.model_dump())

@router.get("/screen-data", response_model=list[ScreenDataResponse], tags=["ScreenData"])
async def get_screen_data(
    builder_id: Optional[UUID] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    filters = {"builder_id": builder_id} if builder_id else None
    return await screen_data_crud.get_all(db, skip=skip, limit=limit, filters=filters)

@router.get("/screen-data/{screen_data_id}", response_model=ScreenDataResponse, tags=["ScreenData"])
async def get_screen_data_by_id(screen_data_id: UUID, db: AsyncSession = Depends(get_db)):
    obj = await screen_data_crud.get_by_id(db, screen_data_id)
    if not obj:
        raise HTTPException(status_code=404, detail="ScreenData not found")
    return obj

@router.patch("/screen-data/{screen_data_id}", response_model=ScreenDataResponse, tags=["ScreenData"])
async def update_screen_data(screen_data_id: UUID, payload: ScreenDataUpdate, db: AsyncSession = Depends(get_db)):
    obj = await screen_data_crud.update(db, screen_data_id, payload.model_dump(exclude_none=True))
    if not obj:
        raise HTTPException(status_code=404, detail="ScreenData not found")
    return obj

@router.delete("/screen-data/{screen_data_id}", tags=["ScreenData"])
async def delete_screen_data(screen_data_id: UUID, db: AsyncSession = Depends(get_db)):
    deleted = await screen_data_crud.delete(db, screen_data_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="ScreenData not found")
    return {"message": "ScreenData deleted successfully"}

@router.get(
    "/preview/{topic_id}",
)
async def preview_topic_xml(
    topic_id: UUID,
    db: AsyncSession = Depends(get_db)
):

    result = await db.execute(
        select(TopicXML).where(
            TopicXML.topic_id == topic_id
        )
    )
  
    topic_xml = result.scalar_one_or_none()

    if not topic_xml:
        raise HTTPException(
            status_code=404,
            detail="No XML found for this topic"
        )

    return {
        "topic_id": str(topic_id),
        "topic_xml":topic_xml.xml_content}
