from decimal import Decimal
from typing import Optional

from sqlalchemy import String, Integer, Numeric
from sqlalchemy.orm import mapped_column, Mapped

from ..db.base import Base


class PriceItem(Base):
    __tablename__ = "price_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    Vendor: Mapped[str] = mapped_column(String(64), nullable=False, comment="Производитель")
    Number: Mapped[str] = mapped_column(String(64), nullable=False, comment="Номер запчасти")
    SearchVendor: Mapped[str] = mapped_column(String(64), nullable=False, comment="Производитель для поиска")
    SearchNumber: Mapped[str] = mapped_column(String(64), nullable=False, comment="Номер для поиска")
    Description: Mapped[Optional[str]] = mapped_column(String(512), comment="Наименование")
    Price: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, comment="Цена")
    Count: Mapped[int] = mapped_column(Integer, nullable=False, comment="Количество")
