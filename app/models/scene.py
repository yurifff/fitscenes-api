from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    Double,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Scene(Base):
    __tablename__ = "scenes"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_scenes_version_positive"),
        CheckConstraint("size_bytes_ios >= 0", name="ck_scenes_size_ios_nonneg"),
        CheckConstraint("size_bytes_android >= 0", name="ck_scenes_size_android_nonneg"),
        CheckConstraint("file_hash_ios ~ '^[a-f0-9]{64}$'", name="ck_scenes_hash_ios_hex"),
        CheckConstraint("file_hash_android ~ '^[a-f0-9]{64}$'", name="ck_scenes_hash_android_hex"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    title_ru: Mapped[str] = mapped_column(Text, nullable=False)
    title_en: Mapped[str] = mapped_column(Text, nullable=False)
    description_ru: Mapped[str] = mapped_column(Text, nullable=False)
    description_en: Mapped[str] = mapped_column(Text, nullable=False)

    animation_speed: Mapped[float] = mapped_column(Double, nullable=False)
    radius_orbit_mul: Mapped[float] = mapped_column(Double, nullable=False)
    azimuth: Mapped[float] = mapped_column(Double, nullable=False)
    elevation: Mapped[float] = mapped_column(Double, nullable=False)
    scaled_center_mul_x: Mapped[float] = mapped_column(Double, nullable=False)
    scaled_center_mul_y: Mapped[float] = mapped_column(Double, nullable=False)
    scaled_center_mul_z: Mapped[float] = mapped_column(Double, nullable=False)

    storage_key_ios: Mapped[str] = mapped_column(Text, nullable=False)
    storage_key_android: Mapped[str] = mapped_column(Text, nullable=False)
    file_hash_ios: Mapped[str] = mapped_column(String(64), nullable=False)
    file_hash_android: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes_ios: Mapped[int] = mapped_column(BigInteger, nullable=False)
    size_bytes_android: Mapped[int] = mapped_column(BigInteger, nullable=False)

    version: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
