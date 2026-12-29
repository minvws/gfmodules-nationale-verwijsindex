from collections.abc import Callable, Iterable
from dataclasses import dataclass

from pydantic import BaseModel


class FeatureInfo(BaseModel):
    id: str
    title: str
    description: str


@dataclass(frozen=True)
class Feature[ConfigT]:
    info: FeatureInfo
    enabled: Callable[[ConfigT], bool]


def select_enabled[ConfigT](features: Iterable[Feature[ConfigT]], config: ConfigT) -> list[FeatureInfo]:
    return [feature.info for feature in features if feature.enabled(config)]
