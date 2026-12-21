from sqlalchemy import CheckConstraint, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CatalogMeta(Base):
    __tablename__ = "catalog_meta"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_catalog_meta_singleton"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    version: Mapped[str] = mapped_column(String, nullable=False)
