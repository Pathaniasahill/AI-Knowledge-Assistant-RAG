from app.core.database import get_session_factory
from app.repositories.knowledge_bases import KnowledgeBaseRepository
from app.services.knowledge_bases import KnowledgeBaseService


def get_knowledge_base_service() -> KnowledgeBaseService:
    return KnowledgeBaseService(get_session_factory(), KnowledgeBaseRepository())
