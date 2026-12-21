from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class LocalizedText(CamelModel):
    ru: str
    en: str


class SceneOut(CamelModel):
    id: int
    code: str
    title: LocalizedText
    description: LocalizedText
    animation_speed: float
    radius_orbit_mul: float
    azimuth: float
    elevation: float
    scaled_center_mul_x: float
    scaled_center_mul_y: float
    scaled_center_mul_z: float
    file_url: str
    file_hash: str
    size_bytes: int
    version: int


class SceneCatalog(CamelModel):
    catalog_version: str
    platform: Literal["ios", "android"]
    items: list[SceneOut]


class ErrorResponse(CamelModel):
    code: str
    message: str
