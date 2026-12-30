# 课序 · Modified 2026-12-31 from GDUTMeow/gdut-course-grabber v3.5.1
"""Local endpoints. Do not send raw upstream errors or request bodies to the UI."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from gdut_course_grabber.api.exc import ApiException
from gdut_course_grabber.utils.eas import AuthorizationFailed, VerifyNeeded, SessionError

from . import account, eas, grabber

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(eas.router, prefix="/eas")
app.include_router(grabber.router, prefix="/grabber")
app.include_router(account.router, prefix="/account")


@app.exception_handler(ApiException)
async def api_exception_handler(_: Request, exc: ApiException) -> JSONResponse:
    return JSONResponse(exc.inner.model_dump(mode="json"), exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"message": "输入格式有误，请检查后重试"}, 422)


@app.exception_handler(AuthorizationFailed)
@app.exception_handler(VerifyNeeded)
@app.exception_handler(SessionError)
async def session_error_handler(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"message": str(exc)}, 503 if isinstance(exc, SessionError) else 401)


@app.exception_handler(Exception)
async def unexpected(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"message": "请求未能完成，请稍后再试"}, 500)
