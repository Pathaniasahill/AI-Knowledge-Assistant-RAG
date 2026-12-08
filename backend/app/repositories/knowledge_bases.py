from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.knowledge_base import KnowledgeBase


class KnowledgeBaseRepository:
    def get_owned(self, session: Session, user_id: UUID, resource_id: UUID) -> KnowledgeBase | None:
        return session.scalar(
            select(KnowledgeBase).where(
                KnowledgeBase.id == resource_id, KnowledgeBase.user_id == user_id
            )
        )

    def list_owned(self, session: Session, user_id: UUID, page: int, limit: int, search: str):
        conditions = [KnowledgeBase.user_id == user_id]
        if search:
            conditions.append(KnowledgeBase.name.icontains(search, autoescape=True))
        total = session.scalar(select(func.count()).select_from(KnowledgeBase).where(*conditions))
        rows = session.scalars(
            select(KnowledgeBase)
            .where(*conditions)
            .order_by(KnowledgeBase.created_at.desc(), KnowledgeBase.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        ).all()
        return rows, total

    def create(self, session: Session, user_id: UUID, name: str, description: str, color: str):
        record = KnowledgeBase(user_id=user_id, name=name, description=description, color=color)
        session.add(record)
        session.flush()
        return record

    def update(self, session: Session, record: KnowledgeBase, fields: dict[str, str]):
        for name, value in fields.items():
            setattr(record, name, value)
        session.flush()
        return record

    def delete(self, session: Session, record: KnowledgeBase):
        session.delete(record)
        session.flush()
