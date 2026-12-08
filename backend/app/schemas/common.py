from pydantic import BaseModel, ConfigDict


class InputSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class ApiResponse[T](BaseModel):
    success: bool = True
    message: str = "Operation completed successfully"
    data: T


class ErrorDetails(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetails
