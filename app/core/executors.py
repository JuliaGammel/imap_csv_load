from concurrent.futures import ProcessPoolExecutor
from typing import Optional, Dict

shared_process_pool: Dict[str, Optional[ProcessPoolExecutor]] = {"process_pool": None}


def get_process_pool() -> ProcessPoolExecutor:
    """
    Отдает инициализированный ProcessPoolExecutor.

    Returns
    -------
    concurrent.futures.ProcessPoolExecutor
        Готовый к работе пул процессов.
    """
    pool = shared_process_pool.get("process_pool")
    if pool is None:
        raise RuntimeError("ProcessPoolExecutor ещё не инициализирован.")
    return pool
