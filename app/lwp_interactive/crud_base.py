# crud_base.py
from __future__ import annotations
from typing import TypeVar, Generic, Type, Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from uuid import UUID

ModelType = TypeVar("ModelType")


class CRUDBase(Generic[ModelType]):
    def __init__(self, model: Type[ModelType]):
        self.model = model

    async def create(self, db: AsyncSession, data: dict) -> ModelType:
        obj = self.model(**data)
        db.add(obj)
        await db.commit()
        await db.refresh(obj)
        return obj

    async def bulk_create(self, db: AsyncSession, data: List[dict]) -> List[ModelType]:
        objs = [self.model(**d) for d in data]
        db.add_all(objs)
        await db.commit()
        return objs

    async def get_by_id(self, db: AsyncSession, id: UUID) -> Optional[ModelType]:
        result = await db.execute(select(self.model).where(self.model.id == id))
        return result.scalar_one_or_none()

    async def get_all(
        self,
        db: AsyncSession,
        skip: int = 0,
        limit: int = 100,
        filters: Optional[dict] = None
    ) -> List[ModelType]:
        query = select(self.model)
        if filters:
            conditions = [
                getattr(self.model, k) == v
                for k, v in filters.items()
                if hasattr(self.model, k)
            ]
            query = query.where(and_(*conditions))
        result = await db.execute(query.offset(skip).limit(limit))
        return result.scalars().all()

    async def get_one_by(self, db: AsyncSession, **kwargs) -> Optional[ModelType]:
        conditions = [
            getattr(self.model, k) == v
            for k, v in kwargs.items()
            if hasattr(self.model, k)
        ]
        result = await db.execute(select(self.model).where(and_(*conditions)))
        return result.scalar_one_or_none()

    async def exists(self, db: AsyncSession, **kwargs) -> bool:
        return await self.get_one_by(db, **kwargs) is not None

    async def count(self, db: AsyncSession, filters: Optional[dict] = None) -> int:
        query = select(self.model)
        if filters:
            conditions = [
                getattr(self.model, k) == v
                for k, v in filters.items()
                if hasattr(self.model, k)
            ]
            query = query.where(and_(*conditions))
        result = await db.execute(query)
        return len(result.scalars().all())

    async def update(self, db: AsyncSession, id: UUID, data: dict) -> Optional[ModelType]:
        obj = await self.get_by_id(db, id)
        if not obj:
            return None
        for key, value in data.items():
            if hasattr(obj, key):
                setattr(obj, key, value)
        await db.commit()
        await db.refresh(obj)
        return obj

    async def upsert(self, db: AsyncSession, filters: dict, data: dict) -> ModelType:
        obj = await self.get_one_by(db, **filters)
        if obj:
            return await self.update(db, obj.id, data)
        return await self.create(db, {**filters, **data})

    async def delete(self, db: AsyncSession, id: UUID) -> bool:
        obj = await self.get_by_id(db, id)
        if not obj:
            return False
        await db.delete(obj)
        await db.commit()
        return True

    async def bulk_delete(self, db: AsyncSession, ids: List[UUID]) -> int:
        result = await db.execute(
            select(self.model).where(self.model.id.in_(ids))
        )
        objs = result.scalars().all()
        for obj in objs:
            await db.delete(obj)
        await db.commit()
        return len(objs)