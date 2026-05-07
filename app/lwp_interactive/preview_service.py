import xml.etree.ElementTree as ET
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from app.lwp_interactive.models import TopicXML, ScreenData, Activity


async def save_step_to_xml(
    db,
    topic_id,
    step_number,
    mode,
    image_url=None,
    audio_url=None,
    speak_line=None,
    question="",
    explanation="",
    options=None,
    answer=None
):
    # -------------------------
    # FETCH ALL SCREEN DATA FOR TOPIC
    # -------------------------
    screens_result = await db.execute(
        select(ScreenData)
        .join(Activity, ScreenData.builder_id == Activity.id)
        .where(Activity.topic_id == topic_id)
        .options(joinedload(ScreenData.activity))
        .order_by(ScreenData.step_number)
    )
    screens = screens_result.scalars().all()

    # -------------------------
    # BUILD XML FROM SCRATCH
    # -------------------------
    root = ET.Element("topic")

    for screen in screens:
        snum = screen.step_number
        smode = screen.activity.type if screen.activity else mode

        step_el = ET.SubElement(root, "step", number=str(snum), mode=smode)

        # Navigation
        navigation_el = ET.SubElement(step_el, "navigation")
        prev_el = ET.SubElement(navigation_el, "prev_step")
        prev_el.text = str(snum - 1) if snum > 1 else ""
        next_el = ET.SubElement(navigation_el, "next_step")
        next_el.text = str(snum + 1)

        # Image
        image_el = ET.SubElement(step_el, "image")
        image_el.text = screen.image_url or ""

        # Audio
        audio_el = ET.SubElement(step_el, "audio")
        audio_el.text = screen.audio_url or ""

        # Speak line
        speak_el = ET.SubElement(step_el, "speak_line")
        speak_el.text = screen.speak_line or ""

        # Question
        question_el = ET.SubElement(step_el, "question")
        question_el.text = screen.question or ""

        # Options (only for options mode)
        if smode == "options" and screen.options:
            options_el = ET.SubElement(step_el, "options")
            for key, value in screen.options.items():
                opt_el = ET.SubElement(options_el, "option", id=key)
                opt_el.text = value

        # Answer
        if smode == "options" and screen.answer:
            answer_el = ET.SubElement(step_el, "answer")
            answer_el.text = screen.answer or ""

        # Explanation
        explanation_el = ET.SubElement(step_el, "explanation")
        explanation_el.text = screen.explanation or ""

    # -------------------------
    # CONVERT TO STRING
    # -------------------------
    updated_xml = ET.tostring(root, encoding="unicode")

    # -------------------------
    # SAVE TO DB
    # -------------------------
    result = await db.execute(
        select(TopicXML).where(TopicXML.topic_id == topic_id)
    )
    topic_xml = result.scalar_one_or_none()

    if not topic_xml:
        topic_xml = TopicXML(
            topic_id=topic_id,
            xml_content=updated_xml
        )
        db.add(topic_xml)
    else:
        topic_xml.xml_content = updated_xml

    await db.commit()

    return updated_xml