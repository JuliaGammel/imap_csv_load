import asyncio
import codecs
import os
from concurrent.futures import ProcessPoolExecutor
from typing import Any, AsyncIterator, Dict, List, Optional, Union

import csv
from pydantic import TypeAdapter, ValidationError

from app.db import SessionLocal
from app.schemas.price_item import PriceItemSchema

# Глобальный экземпляр валидатора, чтобы не создавать его в каждом процессе
PriceItemsValidator = TypeAdapter(List[PriceItemSchema])


def validate_batch_in_process(raw_dict_batch: List[Dict[str, Any]]) -> Union[List[Dict[str, Any]], str]:
    """
    Валидирует батч словарей в отдельном процессе.

    Parameters
    ----------
    raw_dict_batch : List[Dict[str, Any]]
        Список словарей с данными для валидации.

    Returns
    -------
    List[Dict[str, Any]] or str
        Список словарей в случае успеха либо строку с ошибкой.
        Возвращает dict, а не список Pydantic-моделей, чтобы их проще передавать между процессами.
    """
    try:
        validated_rows = PriceItemsValidator.validate_python(raw_dict_batch)
        return [row.model_dump() for row in validated_rows]
    except ValidationError as e:
        return f"Ошибка валидации списка PriceItems: {e}"
    except Exception as e:
        return f"Неизвестная ошибка в процессе валидации списка PriceItems: {e}"


async def iter_csv_rows_from_stream(byte_iter: AsyncIterator[bytes], mapping: Dict[str, str],
                                    *,
                                    validate_batch: int = 1_000) -> AsyncIterator[List[Dict[str, str]]]:
    """
    Построчно читает CVS из байтового потока, сопоставляет колонки по переданному маппингу,
    собирает и возвращает батчи словарей.

    Parameters
    ----------
    byte_iter : AsyncIterator[bytes]
        Асинхронный итератор, отдает фрагменты байтов CSV-файла.
    mapping : Dict[str, str]
        Словарь вида название колонки в файле: название поля модели.
    validate_batch : int, optional
        Размер батча для валидации.

    Yields
    ------
    List[Dict[str, str]]
        Батч словарей, ключи - имена полей.
    """
    decoder = codecs.getincrementaldecoder("utf-8")()
    pending: str = ""
    header_done = False
    idx_map: Dict[int, str] = {}
    required = {"Vendor", "Number", "Description", "Price", "Count"}
    raw_batch: List[Dict[str, str]] = []

    async for chunk in byte_iter:
        text = decoder.decode(chunk)
        text = pending + text
        lines = text.splitlines(keepends=True)
        if lines and not lines[-1].endswith(("\n", "\r")):
            pending = lines.pop()
        else:
            pending = ""

        for line in lines:
            line = line.rstrip("\r\n")
            if not header_done:
                header_cells = next(csv.reader([line], delimiter=";"))
                for pos, raw_name in enumerate(header_cells):
                    dst = mapping.get(raw_name.strip())
                    if dst:
                        idx_map[pos] = dst
                if not required.issubset(idx_map.values()):
                    missing = required - set(idx_map.values())
                    raise RuntimeError(f"Нет обязательных колонок в CVS-файле: {missing}")
                header_done = True
                continue
            if not line:
                continue

            cells = next(csv.reader([line], delimiter=";"))
            kwargs = {dst: cells[src].strip() if src < len(cells) else "" for src, dst in idx_map.items()}
            raw_batch.append(kwargs)
            if len(raw_batch) >= validate_batch:
                yield raw_batch
                raw_batch = []

    if pending:
        line = pending.rstrip("\r\n")
        if not header_done:
            header_cells = next(csv.reader([line], delimiter=";"))
            for pos, raw_name in enumerate(header_cells):
                dst = mapping.get(raw_name.strip())
                if dst:
                    idx_map[pos] = dst
        else:
            if line:
                cells = next(csv.reader([line], delimiter=";"))
                kwargs = {dst: cells[src].strip() if src < len(cells) else "" for src, dst in idx_map.items()}
                raw_batch.append(kwargs)

    if raw_batch:
        yield raw_batch


async def process_csv_attachment(byte_iter: AsyncIterator[bytes], mapping: Dict, executor: ProcessPoolExecutor,
                                 *,
                                 batch_size: int = 50_000,
                                 validate_batch: int = 1_000) -> None:
    """
    Обрабатывает CSV-вложение: валидирует батчи в пуле процессов и вставляет результаты в БД посредством bulk-insert.

    Parameters
    ----------
    byte_iter : AsyncIterator[bytes]
        Асинхронный итератор байтов CSV-файла.
    mapping : Dict[str, str]
        Словарь соответствия заголовков CSV и ключей данных.
    executor : ProcessPoolExecutor
        Исполнитель для запуска валидации в отдельных процессах.
    batch_size : int, optional
        Размер батча для вставки в БД (по умолчанию 50000).
    validate_batch : int, optional
        Размер батча, передаваемого на валидацию (по умолчанию 1000).

    Returns
    -------
    None
    """
    from . import bulk_insert_price_items

    loop = asyncio.get_running_loop()

    # Создаем очередь с ограниченным размером для контроля параллелизма
    queue_size = (os.cpu_count() or 2) * 4
    tasks_queue = asyncio.Queue(maxsize=queue_size)

    async def producer():
        """Читает CSV, создает задачи для валидации и кладет их в очередь."""
        try:
            async for raw_batch in iter_csv_rows_from_stream(byte_iter, mapping, validate_batch=validate_batch):
                future = loop.run_in_executor(executor, validate_batch_in_process, raw_batch)
                await tasks_queue.put(future)
        finally:
            await tasks_queue.put(None)

    async def consumer():
        """Обрабатывает результаты валидации и вставляет данные в базу."""
        validated_for_db: List[Dict] = []
        async with SessionLocal() as session:
            while True:
                future = await tasks_queue.get()

                if future is None:
                    break

                validation_result = await future

                if isinstance(validation_result, list):
                    validated_for_db.extend(validation_result)

                    while len(validated_for_db) >= batch_size:
                        to_insert = validated_for_db[:batch_size]
                        validated_for_db = validated_for_db[batch_size:]
                        await bulk_insert_price_items(to_insert, session)
                else:
                    # Можно добавить опционально логику в случае ошибки - например, остановить
                    # чтение файла и сохранить об этом данные, или просто возвращать ошибку/логировать
                    continue

            if validated_for_db:
                await bulk_insert_price_items(validated_for_db, session)

            await session.commit()

    producer_task = asyncio.create_task(producer())
    consumer_task = asyncio.create_task(consumer())

    await asyncio.gather(producer_task, consumer_task)
