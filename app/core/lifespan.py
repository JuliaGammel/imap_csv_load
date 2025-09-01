import os
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager

from fastapi import FastAPI
from app.core.executors import shared_process_pool


def create_app() -> FastAPI:
    """
    Добавляем создание FastAPI приложения.

    Returns
    ----------
    app : fastapi.FastAPI
        Экземпляр приложения
    """
    app = FastAPI(title="Mail CSV loader", lifespan=lifespan)
    from app.api import prices_router
    app.include_router(prices_router)
    return app


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Добавляем создание и завершение пула.

    Parameters
    ----------
    app : fastapi.FastAPI
        Экземпляр приложения
    """
    max_workers = os.cpu_count() or 2
    executor = ProcessPoolExecutor(max_workers=max_workers)
    shared_process_pool["process_pool"] = executor

    try:
        yield
    finally:
        pool = shared_process_pool.get("process_pool")
        if pool:
            pool.shutdown(wait=True)
