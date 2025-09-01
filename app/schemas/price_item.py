from __future__ import annotations

import re
from decimal import Decimal
from typing import Optional, Any, ClassVar

from pydantic import BaseModel, Field, field_validator, model_validator


class PriceItemSchema(BaseModel):
    """
    Модель строки прайс-листа.

    После создания объекта автоматически заполняются вспомогательные поля
    `search_vendor` и `search_number` для быстрого поиска.

    Attributes
    ----------
    Vendor : str
        Производитель
    Number : str
        Номер запчасти
    SearchVendor : str
        Производитель для поиска
    SearchNumber : str
        Номер для поиска
    Description : Optional[str]
        Наименование
    Price : Decimal
        Цена
    Count : int
        Количество
    """

    model_config: ClassVar[dict[str, Any]] = {
        "str_strip_whitespace": True,
        "validate_default": True,
    }

    Vendor: str = Field(..., max_length=64)
    Number: str = Field(..., max_length=64)
    Description: Optional[str] = Field(None, max_length=512)
    Price: Decimal
    Count: int

    # Поля для поиска (автоматические)
    SearchVendor: str = ""
    SearchNumber: str = ""

    # Регулярные выражения
    _re_not_alnum: ClassVar[re.Pattern] = re.compile(r"[^0-9A-Za-z]+")
    _re_digits: ClassVar[re.Pattern] = re.compile(r"\d+")

    @staticmethod
    def _normalize_for_search(value: str) -> str:
        """
        Удаляем нецифернобуквенные символы и преобразуем к верхнему регистру

        Parameters
        ----------
        value : str
            Входная строка

        Returns
        -------
        str
            Нормализованная строка из букв и цифр
        """
        return PriceItemSchema._re_not_alnum.sub("", value or "").upper()

    @staticmethod
    def _parse_count(raw: str) -> int:
        """
        Преобразовать строковое представление количества к int.

        Parameters
        ----------
        raw : str
            Входная строка

        Returns
        -------
        int
            Количество

        Notes
        ------
        В случае >число или <число записываем просто число. В случае диапазона число1-число2 записываем число2.
        Если у нас строка уже число - оставим без изменений.
        """
        if not raw:
            return 0

        raw = raw.strip()
        # Диапазон - берем правую границу диапазона
        if "-" in raw:
            left, right = raw.split("-", 1)
            m = PriceItemSchema._re_digits.search(right)
            if m:
                return int(m.group())
            raise ValueError(f"Не удалось извлечь число в '{raw}'")

        # Оставляем только числа - в случае неравенства знак неравенства обрежется
        count = PriceItemSchema._re_digits.search(raw)
        if count:
            return int(count.group())

        # Если дошло до этого момента - не удалось провалидировать
        raise ValueError(f"Не удалось интерпретировать количество из '{count}'")

    @field_validator("Description", mode="before")
    def _trim_description(cls, v: Optional[str]) -> Optional[str]:
        """
        Обрезать описание до 512 символов.

        Parameters
        ----------
        v : Optional[str]
            Исходная строка

        Returns
        -------
        Optional[str]
            Обрезанная строка либо None
        """
        return None if v is None else v[:512]

    @field_validator("Price", mode="before")
    def _cast_price(cls, v: Any) -> Decimal:
        """
        Привести входное значение цены к Decimal.

        Parameters
        ----------
        v : Any
            Исходное значение

        Returns
        -------
        Decimal
            Числовое значение цены
        """
        if v == '':
            return Decimal(0)
        if isinstance(v, Decimal):
            return v
        s: str = str(v).replace("\xa0", "").replace(" ", "")  # убираем обычные и неразрывные пробелы
        s = s.replace(",", ".").strip()
        return Decimal(s)

    @field_validator("Count", mode="before")
    def _cast_count(cls, v: Any) -> int:
        """
        Привести входное значение к Int.

        Parameters
        ----------
        v : Any
            Исходное значение

        Returns
        -------
        int
            Числовое значение количества
        """
        return v if isinstance(v, int) else cls._parse_count(str(v))

    @model_validator(mode="after")
    def _fill_search_fields(self) -> "PriceItemSchema":
        """
        Заполнить служебные поисковые поля после основной валидации.

        Returns
        -------
        PriceItemSchema
            Экземпляр модели
        """
        object.__setattr__(self, "SearchVendor", self._normalize_for_search(self.Vendor))
        object.__setattr__(self, "SearchNumber", self._normalize_for_search(self.Number))
        return self
