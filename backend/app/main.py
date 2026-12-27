from contextlib import asynccontextmanager
import os
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles
from .api.preferences import router as preferences_router
from .api.reports import router as reports_router
from .settings import ROOT
from .api.routes import router
from .api.studio import router as studio_router
from .api.ml import router as ml_router
from .services.ml_jobs import shutdown
from .api.cleaning import router as cleaning_router
from .services.store import initialize


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize()
    try:
        yield
    finally:
        shutdown()


app = FastAPI(title="DataLens Local API", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None)
ui_port = int(os.getenv("DATALENS_UI_PORT", "5173"))
api_port = int(os.getenv("DATALENS_API_PORT", "8000"))
origins = [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (ui_port, api_port)]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.add_middleware(CORSMiddleware, allow_origins=origins,
                   allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])
@app.middleware("http")
async def check_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method in {"POST", "DELETE"} and origin and origin not in origins:
        return JSONResponse({"detail": "Use the local DataLens workspace to modify datasets."}, status_code=403)
    return await call_next(request)


app.include_router(preferences_router)
app.include_router(reports_router)
app.include_router(router)
app.include_router(cleaning_router)
app.include_router(studio_router)
app.include_router(ml_router)


@app.exception_handler(ValueError)
async def invalid_data(request: Request, error: ValueError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})



assets = ROOT / "frontend/node_modules/swagger-ui-dist"
if assets.is_dir():
    app.mount("/docs-assets", StaticFiles(directory=assets), name="docs-assets")


@app.get("/docs", include_in_schema=False)
def docs():
    return get_swagger_ui_html(openapi_url="/openapi.json", title="DataLens API",
                               swagger_js_url="/docs-assets/swagger-ui-bundle.js",
                               swagger_css_url="/docs-assets/swagger-ui.css",
                               swagger_favicon_url="/docs-assets/favicon-32x32.png",
                               swagger_ui_parameters={"validatorUrl": None})
