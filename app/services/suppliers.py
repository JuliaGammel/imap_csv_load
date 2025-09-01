from app.db.session import SessionLocal
from app.models.supplier import Supplier
from fastapi import HTTPException
from sqlalchemy import select


async def get_supplier_by_email(sender_email: str) -> Supplier:
    """
    Находит поставщика по почте в таблице suppliers.

    Parameters
    ----------
    sender_email : str
        E-mail поставщика, которого мы ищем.

    Returns
    -------
    Supplier
        Модель поставщика, если нашли.
    """
    async with SessionLocal() as session:
        res = await session.execute(
            select(Supplier).where(Supplier.email == sender_email)
        )
        supplier = res.scalar_one_or_none()
        if not supplier:
            raise HTTPException(
                status_code=422,
                detail=f"Поставщик с e-mail {sender_email} не зарегистрирован"
            )
        return supplier
