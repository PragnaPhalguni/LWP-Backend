# crud.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from typing import List

from app.lwp_interactive.models import Topic, Context, Step, Activity, ScreenData
from app.lwp_interactive.crud_base import CRUDBase


class TopicCRUD(CRUDBase[Topic]):
    async def get_by_subject(self, db: AsyncSession, subject_name: str) -> List[Topic]:
        return await self.get_all(db, filters={"subject_name": subject_name})

    async def get_by_board_and_class(self, db: AsyncSession, board: str, class_: str) -> List[Topic]:
        result = await db.execute(
            select(Topic).where(Topic.board == board, Topic.class_ == class_)
        )
        return result.scalars().all()


class ContextCRUD(CRUDBase[Context]):
    async def get_by_topic(self, db: AsyncSession, topic_id: UUID) -> List[Context]:
        return await self.get_all(db, filters={"topic_id": topic_id})


class StepCRUD(CRUDBase[Step]):
    async def get_by_topic_and_context(
        self, db: AsyncSession, topic_id: UUID, context_id: UUID
    ) -> List[Step]:
        result = await db.execute(
            select(Step).where(
                Step.topic_id == topic_id,
                Step.context_id == context_id
            ).order_by(Step.step_count)
        )
        return result.scalars().all()


class ActivityCRUD(CRUDBase[Activity]):
    async def get_by_topic(self, db: AsyncSession, topic_id: UUID) -> List[Activity]:
        return await self.get_all(db, filters={"topic_id": topic_id})


class ScreenDataCRUD(CRUDBase[ScreenData]):
    async def get_by_activity(self, db: AsyncSession, builder_id: UUID) -> List[ScreenData]:
        return await self.get_all(db, filters={"builder_id": builder_id})


topic_crud = TopicCRUD(Topic)
context_crud = ContextCRUD(Context)
step_crud = StepCRUD(Step)
activity_crud = ActivityCRUD(Activity)
screen_data_crud = ScreenDataCRUD(ScreenData)