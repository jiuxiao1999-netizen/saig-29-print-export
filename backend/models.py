from copy import deepcopy
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .config import DEFAULTS, LIMITS, Problem, now
from .naming import validate_template

Mode = Literal["mirror", "cover", "contain"]
Color = Field(default=None, pattern=r"^#[a-fA-F0-9]{6}$")


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Tier(Model):
    label: str = Field(min_length=1, max_length=40)
    dpi_threshold: int
    bleed_mm: float = Field(ge=0, le=100)


class Settings(Model):
    version: Literal[1]
    strict_mode: bool
    default_bleed_mode: Mode
    naming_template: str
    slug_mm: Literal[14]
    max_pdf_side_mm: Literal[5080]
    scale_policy: Literal["auto_standard"]
    bg_color: str = Field(pattern=r"^#[a-fA-F0-9]{6}$")
    tiers: dict[str, Tier]
    updated_at: str


def update_settings(previous, patch):
    result = deepcopy(previous or DEFAULTS)
    try:
        for k, v in patch.items():
            if k == "tiers":
                for key, values in v.items():
                    if not isinstance(values, dict):
                        raise ValueError
                    result[k][key].update(values)
            else:
                result[k] = v
        result["updated_at"] = now()
        model = Settings.model_validate(result)
        for key, tier in model.tiers.items():
            low, high = LIMITS[key]
            if not low <= tier.dpi_threshold <= high:
                raise ValueError
        validate_template(model.naming_template)
        return model.model_dump()
    except (ValidationError, ValueError, TypeError, KeyError, AttributeError):
        raise Problem("E_SETTINGS_INVALID", "设置无效，请检查档位阈值、出血、底色和比例策略") from None


class Selection(Model):
    material_code: str
    bleed_mode: Mode | None = None
    sample_key: str | None = None
    allow_low_dpi: bool | None = None
    bg_color: str | None = Color


class JobRequest(Model):
    dataset_id: str
    strict_mode: bool | None = None
    bleed_mode: Mode | None = None
    use_builtin_samples: bool = False
    allow_low_dpi: bool = False
    fail_hard: bool = False
    bg_color: str | None = Color
    items: list[Selection] | None = None
