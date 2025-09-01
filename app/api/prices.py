from concurrent.futures import ProcessPoolExecutor

from fastapi import APIRouter, BackgroundTasks, Depends
from app.core.executors import get_process_pool
from app.core.background_jobs import start_loading_prices

router = APIRouter(prefix="/prices", tags=["prices"])


@router.post("/load_from_mail", status_code=202)
async def load_prices(bg: BackgroundTasks, executor: ProcessPoolExecutor = Depends(get_process_pool)) -> dict[str, str]:
    """
    Запуск чтение почты и парс csv-файлов фоном.

    Parameters
    ----------
    bg : fastapi.BackgroundTasks
        Для фоновых задач
    executor : concurrent.futures.ProcessPoolExecutor
        Пул процессов

    Returns
    -------
    dict[str, str]
        Детали ответа
    """
    bg.add_task(start_loading_prices, executor)
    return {"detail": "Запущен поиск и парс прайс-листа."}
