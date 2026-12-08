from fastapi import APIRouter, Depends

from app.controllers import knowledge_bases as controllers
from app.dependencies.auth import require_csrf
from app.schemas.common import ApiResponse
from app.schemas.knowledge_bases import KnowledgeBaseList, KnowledgeBaseOutput

router = APIRouter(prefix="/api/v1/knowledge-bases", tags=["knowledge bases"])
protected = [Depends(require_csrf)]
router.add_api_route(
    "",
    controllers.create,
    methods=["POST"],
    status_code=201,
    dependencies=protected,
    response_model=ApiResponse[KnowledgeBaseOutput],
)
router.add_api_route(
    "", controllers.list_owned, methods=["GET"], response_model=ApiResponse[KnowledgeBaseList]
)
router.add_api_route(
    "/{resource_id}",
    controllers.get,
    methods=["GET"],
    response_model=ApiResponse[KnowledgeBaseOutput],
)
router.add_api_route(
    "/{resource_id}",
    controllers.update,
    methods=["PATCH"],
    dependencies=protected,
    response_model=ApiResponse[KnowledgeBaseOutput],
)
router.add_api_route(
    "/{resource_id}",
    controllers.delete,
    methods=["DELETE"],
    dependencies=protected,
    response_model=ApiResponse[None],
)
