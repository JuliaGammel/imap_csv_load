from typing import List, Dict, Any

from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PriceItem


async def bulk_insert_price_items(rows: List[Dict[str, Any]], session: AsyncSession) -> None:

    """
    Вставка записей в таблицу price_items посредством bulk-insert. Предполагается, что строки уже валидированы.

    Parameters
    ----------
    rows : list[dict[str, Any]]
        Список словарей, каждый из которых должен совпадать с колонками PriceItems для вставки.
        Можно убрать эту логику и добавить сюда валидацию, но текущая реализация позволяет извне распараллелить
        валидацию, не перекладывая это на функцию вставки данных.
    session : sqlalchemy.ext.asyncio.AsyncSession
        Открытая асинхронная сессия SQLAlchemy. Коммит/rollback предполагается извне. В рамках логики приложения
        позволяет откатывать всё в случае неудачной загрузки файла, что позволяет добавить отслеживание "обработанных"
        файлов и в случае неудачи другую логику или retry.

    Returns
    -------
    None
    """
    if not rows:
        return

    await session.execute(
        insert(PriceItem),
        rows,
    )
