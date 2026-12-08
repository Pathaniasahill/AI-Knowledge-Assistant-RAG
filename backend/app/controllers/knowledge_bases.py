from typing import Annotated
from uuid import UUID

from fastapi import Depends, Query

from app.core.security import AuthContext
from app.dependencies.auth import require_actor
from app.dependencies.knowledge_bases import get_knowledge_base_service
from app.schemas.common import ApiResponse
from app.schemas.knowledge_bases import (
    KnowledgeBaseCreate,
    KnowledgeBaseList,
    KnowledgeBaseOutput,
    KnowledgeBaseUpdate,
)
from app.services.knowledge_bases import KnowledgeBaseService

Actor = Annotated[AuthContext, Depends(require_actor)]
Service = Annotated[KnowledgeBaseService, Depends(get_knowledge_base_service)]


def create(data: KnowledgeBaseCreate, actor: Actor, service: Service):
    result = service.create(actor, data.name, data.description, data.color)
    return ApiResponse(data=KnowledgeBaseOutput.model_validate(result))


def list_owned(
    actor: Actor,
    service: Service,
    page: Annotated[int, Query(ge=1, le=100000)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str, Query(max_length=250)] = "",
):
    rows, total = service.list_owned(actor, page, limit, search)
    return ApiResponse(
        data=KnowledgeBaseList(
            items=[KnowledgeBaseOutput.model_validate(row) for row in rows],
            total=total,
            page=page,
            limit=limit,
        )
    )


def get(resource_id: UUID, actor: Actor, service: Service):
    return ApiResponse(data=KnowledgeBaseOutput.model_validate(service.get(actor, resource_id)))


def update(resource_id: UUID, data: KnowledgeBaseUpdate, actor: Actor, service: Service):
    result = service.update(actor, resource_id, data.model_dump(exclude_unset=True))
    return ApiResponse(data=KnowledgeBaseOutput.model_validate(result))


def delete(resource_id: UUID, actor: Actor, service: Service):
    service.delete(actor, resource_id)
    return ApiResponse[None](data=None, message="Knowledge base deleted")
