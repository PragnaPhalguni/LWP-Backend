from sqlalchemy.future import select
from app.lwp_interactive.models import TopicXML
import xml.etree.ElementTree as ET


async def save_step_to_xml(
    db,
    topic_id,
    step_number,
    mode,
    image_url,
    question,
    explanation,
    options=None,
    answer=None
):

    # -------------------------
    # GET EXISTING XML
    # -------------------------

    result = await db.execute(
        select(TopicXML).where(
            TopicXML.topic_id == topic_id
        )
    )

    topic_xml = result.scalar_one_or_none()

    # -------------------------
    # LOAD OR CREATE ROOT
    # -------------------------

    if topic_xml and topic_xml.xml_content:

        root = ET.fromstring(
            topic_xml.xml_content
        )

    else:

        root = ET.Element("topic")

    # -------------------------
    # CHECK IF STEP EXISTS
    # -------------------------

    existing_step = root.find(
        f"./step[@number='{step_number}']"
    )

    if existing_step is not None:

        print(f"♻️ Replacing Step {step_number}")

        root.remove(existing_step)

    else:

        print(f"➕ Appending Step {step_number}")

    # -------------------------
    # CREATE NEW STEP
    # -------------------------

    step_el = ET.SubElement(
        root,
        "step",
        number=str(step_number),
        mode=mode
    )

    # -------------------------
    # NAVIGATION
    # -------------------------

    navigation_el = ET.SubElement(
        step_el,
        "navigation"
    )

    prev_el = ET.SubElement(
        navigation_el,
        "prev_step"
    )

    if step_number > 1:
        prev_el.text = str(step_number - 1)
    else:
        prev_el.text = ""

    next_el = ET.SubElement(
        navigation_el,
        "next_step"
    )

    next_el.text = str(step_number + 1)

    # -------------------------
    # IMAGE
    # -------------------------

    image_el = ET.SubElement(
        step_el,
        "image"
    )

    image_el.text = image_url or ""

    # -------------------------
    # QUESTION
    # -------------------------

    question_el = ET.SubElement(
        step_el,
        "question"
    )

    question_el.text = question or ""

    # -------------------------
    # OPTIONS MODE
    # -------------------------

    if mode == "options" and options:

        options_el = ET.SubElement(
            step_el,
            "options"
        )

        for key, value in options.items():

            opt_el = ET.SubElement(
                options_el,
                "option",
                id=key
            )

            opt_el.text = value

    # -------------------------
    # ANSWER
    # -------------------------

    if mode == "options" and answer:

        answer_el = ET.SubElement(
            step_el,
            "answer"
        )

        answer_el.text = answer

    # -------------------------
    # EXPLANATION
    # -------------------------

    explanation_el = ET.SubElement(
        step_el,
        "explanation"
    )

    explanation_el.text = explanation or ""

    # -------------------------
    # SORT STEPS
    # -------------------------

    steps = root.findall("step")

    steps_sorted = sorted(
        steps,
        key=lambda x: int(
            x.attrib["number"]
        )
    )

    for s in steps:
        root.remove(s)

    for s in steps_sorted:
        root.append(s)

    # -------------------------
    # CONVERT TO STRING
    # -------------------------

    updated_xml = ET.tostring(
        root,
        encoding="unicode"
    )

    # -------------------------
    # SAVE TO DB
    # -------------------------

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