from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1.router import router as v1_router

app = FastAPI(title="FitScenes API", version="1.0.0")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    message = "Invalid request parameters"
    errors = exc.errors()
    if errors:
        first = errors[0]
        loc_all = list(first.get("loc", ()))
        kind = str(loc_all[0]) if loc_all else "parameter"
        loc_parts = [str(p) for p in loc_all if p not in ("query", "body", "path")]
        loc_name = ".".join(loc_parts) or "parameter"

        if first.get("type") == "missing":
            message = f"{kind.capitalize()} parameter '{loc_name}' is required"
        else:
            message = f"Invalid value for {kind} parameter '{loc_name}': {first.get('msg')}"

    return JSONResponse(
        status_code=400,
        content={"code": "bad_request", "message": message},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"code": "internal_error", "message": "Something went wrong"},
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


app.include_router(v1_router, prefix="/api/v1")
