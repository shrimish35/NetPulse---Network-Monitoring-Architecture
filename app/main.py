from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import structlog

import app.db.models
from app.db.database import Base, engine
from app.logging_config import configure_logging, safe_device_id
from app.request_id import RequestIDMiddleware
from app.routes.analytics import router as analytics_router
from app.routes.devices import router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
	configure_logging()
	Base.metadata.create_all(bind=engine)
	yield


app = FastAPI(title="NetPulse", version="1.0.0", lifespan=lifespan)
app.include_router(router)
app.include_router(analytics_router)


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(request: Request, error: DeviceAlreadyExistsError):
	structlog.get_logger(__name__).warning(
		"device_already_exists",
		error_type=type(error).__name__,
		device_id=safe_device_id(error.device_id),
	)
	return JSONResponse(status_code=409, content={"detail": str(error)})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(request: Request, error: DeviceNotFoundError):
	structlog.get_logger(__name__).warning(
		"device_not_found",
		error_type=type(error).__name__,
		device_id=safe_device_id(error.device_id),
	)
	return JSONResponse(status_code=404, content={"detail": str(error)})


app.middleware_stack = RequestIDMiddleware(app.build_middleware_stack())