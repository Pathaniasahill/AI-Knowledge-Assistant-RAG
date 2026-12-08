from uuid import UUID

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.common import IdentityMixin


class KnowledgeBase(IdentityMixin, Base):
    __tablename__ = "knowledge_bases"
    __table_args__ = (Index("ix_kb_owner_created", "user_id", "created_at", "id"),)

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(2000), default="")
    color: Mapped[str] = mapped_column(String(7), default="#285A43")
