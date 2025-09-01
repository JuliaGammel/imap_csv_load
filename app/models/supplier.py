import uuid
import sqlalchemy
from sqlalchemy import String, JSON
from sqlalchemy.orm import mapped_column, Mapped

from ..db.base import Base


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[uuid.UUID] = mapped_column(
        sqlalchemy.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=True)
    mapping: Mapped[dict] = mapped_column(JSON, nullable=False)
