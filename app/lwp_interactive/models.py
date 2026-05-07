import uuid
from app.db.config import Base
from sqlalchemy import (
    Column, String, Text, Integer, ForeignKey, CheckConstraint
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

def gen_uuid():
    return str(uuid.uuid4())

class Topic(Base):
    __tablename__ = "topics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    topic_name = Column(String(255), unique=True, nullable=False)
    subject_name = Column(String(100), nullable=False)
    class_ = Column("class", String(50), nullable=False)
    board = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)

    topic_xml = relationship(
        "TopicXML",
        back_populates="topic",
        uselist=False,
        cascade="all, delete-orphan"
    )

    contexts = relationship("Context", back_populates="topic", cascade="all, delete-orphan")
    steps = relationship("Step", back_populates="topic", cascade="all, delete-orphan")
    activities = relationship("Activity", back_populates="topic", cascade="all, delete-orphan")


class Context(Base):
    __tablename__ = "contexts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    generated_context = Column(Text, nullable=True)
    image_key = Column(String, nullable=True)
    image_description = Column(Text, nullable=True)
    topic_id = Column(UUID(as_uuid=True), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False)

    topic = relationship("Topic", back_populates="contexts")
    steps = relationship("Step", back_populates="context", cascade="all, delete-orphan")


class Step(Base):
    __tablename__ = "steps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    step_count = Column(Integer, nullable=False)
    step_data = Column(Text, nullable=True)
    step_heading = Column(String(255), nullable=True) 
    step_datatype = Column(String(50), nullable=True)
    topic_id = Column(UUID(as_uuid=True), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False)
    context_id = Column(UUID(as_uuid=True), ForeignKey("contexts.id", ondelete="CASCADE"), nullable=False)

    topic = relationship("Topic", back_populates="steps")
    context = relationship("Context", back_populates="steps")


class Activity(Base):
    __tablename__ = "activity"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    type = Column(
        String(50),
        CheckConstraint("type IN ('options', 'interactive')"),
        nullable=True
    )
    topic_id = Column(UUID(as_uuid=True), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False)

    topic = relationship("Topic", back_populates="activities")
    screen_data = relationship("ScreenData", back_populates="activity", cascade="all, delete-orphan")


class ScreenData(Base):
    __tablename__ = "screen_data"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    step_number = Column(Integer, nullable=True)
    question = Column(Text, nullable=True)
    options = Column(JSONB, nullable=True)
    answer = Column(Text, nullable=True)
    explanation = Column(Text, nullable=True)
    image_url = Column(Text, nullable=True)

    audio_url = Column(Text, nullable=True)   
    speak_line = Column(Text, nullable=True)

    builder_id = Column(
        UUID(as_uuid=True),
        ForeignKey("activity.id", ondelete="CASCADE"),
        nullable=False
    )

    activity = relationship("Activity", back_populates="screen_data")

class TopicXML(Base):
    __tablename__="topic_xml"
    id=Column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4)
    topic_id=Column(
        UUID(as_uuid=True),
        ForeignKey("topics.id",ondelete="CASCADE"),
        nullable=False,
        unique=True
    )
    xml_content=Column(Text,nullable=False)
    topic=relationship(
        "Topic",
        back_populates="topic_xml"
    )