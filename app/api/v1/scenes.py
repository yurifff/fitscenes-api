import hashlib
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_session
from app.models import CatalogMeta, Scene
from app.schemas.scene import LocalizedText, SceneCatalog, SceneOut

router = APIRouter(prefix="/scenes", tags=["Scenes"])

CACHE_CONTROL = "public, max-age=60"


def build_etag(catalog_version: str, platform: str) -> str:
    raw = f"{catalog_version}:{platform}".encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return f'"{digest}"'


def parse_if_none_match(value: str | None) -> set[str]:
    if not value:
        return set()
    result: set[str] = set()
    for part in value.split(","):
        part = part.strip()
        if part.startswith("W/"):
            part = part[2:].strip()
        if part:
            result.add(part)
    return result


@router.get("", response_model=SceneCatalog)
async def list_scenes(
    response: Response,
    platform: Literal["ios", "android"] = Query(..., description="Target platform"),
    if_none_match: str | None = Header(default=None, alias="If-None-Match"),
    session: AsyncSession = Depends(get_session),
):
    meta = await session.get(CatalogMeta, 1)
    catalog_version = meta.version if meta is not None else ""
    etag = build_etag(catalog_version, platform)

    if etag in parse_if_none_match(if_none_match):
        return Response(
            status_code=304,
            headers={"ETag": etag, "Cache-Control": CACHE_CONTROL},
        )

    scenes = (
        await session.scalars(
            select(Scene).where(Scene.is_active.is_(True)).order_by(Scene.id)
        )
    ).all()

    base = settings.CDN_BASE_URL.rstrip("/")
    items: list[SceneOut] = []

    for scene in scenes:
        if platform == "ios":
            storage_key = scene.storage_key_ios
            file_hash = scene.file_hash_ios
            size_bytes = scene.size_bytes_ios
        else:
            storage_key = scene.storage_key_android
            file_hash = scene.file_hash_android
            size_bytes = scene.size_bytes_android

        items.append(
            SceneOut(
                id=scene.id,
                code=scene.code,
                title=LocalizedText(ru=scene.title_ru, en=scene.title_en),
                description=LocalizedText(ru=scene.description_ru, en=scene.description_en),
                animation_speed=scene.animation_speed,
                radius_orbit_mul=scene.radius_orbit_mul,
                azimuth=scene.azimuth,
                elevation=scene.elevation,
                scaled_center_mul_x=scene.scaled_center_mul_x,
                scaled_center_mul_y=scene.scaled_center_mul_y,
                scaled_center_mul_z=scene.scaled_center_mul_z,
                file_url=f"{base}/{storage_key.lstrip('/')}",
                file_hash=file_hash,
                size_bytes=size_bytes,
                version=scene.version,
            )
        )

    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = CACHE_CONTROL
    return SceneCatalog(
        catalog_version=catalog_version,
        platform=platform,
        items=items,
    )
