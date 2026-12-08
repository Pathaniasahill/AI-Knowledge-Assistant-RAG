from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import AppError
from app.core.security import AuthContext
from app.repositories.knowledge_bases import KnowledgeBaseRepository


class KnowledgeBaseService:
    def __init__(self, factory: sessionmaker[Session], repository: KnowledgeBaseRepository):
        self.factory = factory
        self.repository = repository

    def _owned(self, session: Session, actor: AuthContext, resource_id: UUID):
        record = self.repository.get_owned(session, actor.user_id, resource_id)
        if record is None:
            raise AppError("KNOWLEDGE_BASE_NOT_FOUND", "Knowledge base not found", 404)
        return record

    def create(self, actor: AuthContext, name: str, description: str, color: str):
        with self.factory.begin() as session:
            record = self.repository.create(session, actor.user_id, name, description, color)
        return record

    def list_owned(self, actor: AuthContext, page: int, limit: int, search: str):
        with self.factory() as session:
            return self.repository.list_owned(session, actor.user_id, page, limit, search)

    def get(self, actor: AuthContext, resource_id: UUID):
        with self.factory() as session:
            return self._owned(session, actor, resource_id)

    def update(self, actor: AuthContext, resource_id: UUID, fields: dict[str, str]):
        if not fields or not fields.keys() <= {"name", "description", "color"}:
            raise AppError(
                "INVALID_UPDATE", "Only knowledge-base editable fields may be changed", 422
            )
        with self.factory.begin() as session:
            record = self.repository.update(
                session, self._owned(session, actor, resource_id), fields
            )
        return record

    def delete(self, actor: AuthContext, resource_id: UUID):
        with self.factory.begin() as session:
            self.repository.delete(session, self._owned(session, actor, resource_id))
