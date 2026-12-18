import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from src.errors import DomainError

CODES = {
    "INVALID_REQUEST": 400,
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "VALIDATION_ERROR": 422,
    "NON_WORKING_DAY": 422,
    "RESOURCE_INACTIVE": 409,
    "INVALID_STATE": 409,
    "SLOT_TAKEN": 409,
    "BOOKING_LIMIT_REACHED": 409,
    "IDEMPOTENCY_MISMATCH": 409,
    "EQUIPMENT_EXISTS": 409,
    "EQUIPMENT_IN_USE": 409,
}


def error(code, message, details=None, http_code=None):
    number = http_code or CODES.get(code, 500)
    return JSONResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "details": details or [],
                "request_id": uuid4().hex,
            }
        },
        status_code=number,
        headers={"WWW-Authenticate": "Bearer"} if number == 401 else None,
    )


def register_handlers(app: FastAPI):
    @app.exception_handler(DomainError)
    async def domain(request: Request, exc: DomainError):
        return error(exc.code, str(exc), exc.details)

    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, exc: RequestValidationError):
        details = []
        for problem in exc.errors():
            if problem["type"] == "json_invalid":
                return error("INVALID_REQUEST", "Некорректный JSON")
            field = ".".join(map(str, problem["loc"][1:]))
            issue = {
                "missing": "required",
                "greater_than_equal": "minimum",
                "less_than_equal": "maximum",
                "literal_error": "enum",
            }.get(problem["type"], "format")
            details.append({"field": field, "issue": issue, "message": problem["msg"]})
        return error("VALIDATION_ERROR", "Некорректные данные запроса", details)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        code = "NOT_FOUND" if exc.status_code == 404 else "INVALID_REQUEST"
        return error(code, "Проверьте адрес и метод запроса", http_code=exc.status_code)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        logging.exception("Ошибка обработки запроса")
        return error("INTERNAL_ERROR", "Внутренняя ошибка сервиса")
