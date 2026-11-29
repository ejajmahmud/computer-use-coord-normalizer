"""Core coordinate transformation engine for vision-based computer use agents."""
from dataclasses import dataclass
from typing import Optional, Sequence


class CoordTransformError(ValueError):
    """Raised when normalized coordinates, display geometry, or safe-zone checks fail."""


@dataclass(frozen=True)
class DisplayGeometry:
    display_id: str
    origin_x: int
    origin_y: int
    logical_width: int
    logical_height: int
    scale_factor: float = 1.0

    def __post_init__(self) -> None:
        if self.logical_width <= 0 or self.logical_height <= 0:
            raise CoordTransformError("Display logical dimensions must be positive")
        if self.scale_factor <= 0:
            raise CoordTransformError("Display scale_factor must be positive")


@dataclass(frozen=True)
class ViewportState:
    scroll_x: float = 0.0
    scroll_y: float = 0.0
    crop_x: float = 0.0
    crop_y: float = 0.0
    crop_width: Optional[float] = None
    crop_height: Optional[float] = None
    scale_max: float = 1000.0

    def __post_init__(self) -> None:
        if self.scale_max <= 0:
            raise CoordTransformError("scale_max must be positive")
        if self.crop_width is not None and self.crop_width <= 0:
            raise CoordTransformError("crop_width must be positive")
        if self.crop_height is not None and self.crop_height <= 0:
            raise CoordTransformError("crop_height must be positive")


@dataclass(frozen=True)
class RectZone:
    x: float
    y: float
    width: float
    height: float
    label: str = "forbidden"

    def contains(self, px: float, py: float) -> bool:
        return self.x <= px < (self.x + self.width) and self.y <= py < (self.y + self.height)


@dataclass(frozen=True)
class MappedPoint:
    display_id: str
    logical_x: float
    logical_y: float
    physical_x: int
    physical_y: int
    document_x: float
    document_y: float
    clamped: bool


class CoordNormalizer:
    """Transforms normalized VLM coordinates across displays, crops, scroll offsets, and safe zones."""

    def to_screen_logical(
        self,
        norm_x: float,
        norm_y: float,
        display: DisplayGeometry,
        viewport: Optional[ViewportState] = None,
        clamp_margin: float = 0.0,
        strict_bounds: bool = True,
        forbidden_zones: Optional[Sequence[RectZone]] = None,
    ) -> MappedPoint:
        vp = viewport or ViewportState()
        if strict_bounds and not (0.0 <= norm_x <= vp.scale_max and 0.0 <= norm_y <= vp.scale_max):
            raise CoordTransformError(f"Normalized coords ({norm_x}, {norm_y}) outside [0, {vp.scale_max}]")

        nx = min(max(norm_x, 0.0), vp.scale_max)
        ny = min(max(norm_y, 0.0), vp.scale_max)
        clamped = (nx != norm_x) or (ny != norm_y)

        crop_w = vp.crop_width if vp.crop_width is not None else float(display.logical_width)
        crop_h = vp.crop_height if vp.crop_height is not None else float(display.logical_height)

        local_x = vp.crop_x + (nx / vp.scale_max) * crop_w
        local_y = vp.crop_y + (ny / vp.scale_max) * crop_h

        doc_x = local_x + vp.scroll_x
        doc_y = local_y + vp.scroll_y

        min_x = display.origin_x + clamp_margin
        max_x = display.origin_x + display.logical_width - 1 - clamp_margin
        min_y = display.origin_y + clamp_margin
        max_y = display.origin_y + display.logical_height - 1 - clamp_margin
        if min_x > max_x or min_y > max_y:
            raise CoordTransformError("clamp_margin exceeds half of display dimensions")

        raw_screen_x = display.origin_x + local_x
        raw_screen_y = display.origin_y + local_y

        screen_x = min(max(raw_screen_x, min_x), max_x)
        screen_y = min(max(raw_screen_y, min_y), max_y)
        if screen_x != raw_screen_x or screen_y != raw_screen_y:
            clamped = True

        for zone in forbidden_zones or ():
            if zone.contains(screen_x, screen_y):
                raise CoordTransformError(
                    f"Target ({screen_x:.1f}, {screen_y:.1f}) falls inside forbidden zone {zone.label!r}"
                )

        phys_x = int(round(screen_x * display.scale_factor))
        phys_y = int(round(screen_y * display.scale_factor))

        return MappedPoint(
            display_id=display.display_id,
            logical_x=round(screen_x, 3),
            logical_y=round(screen_y, 3),
            physical_x=phys_x,
            physical_y=phys_y,
            document_x=round(doc_x, 3),
            document_y=round(doc_y, 3),
            clamped=clamped,
        )

    def to_normalized(
        self,
        logical_x: float,
        logical_y: float,
        display: DisplayGeometry,
        viewport: Optional[ViewportState] = None,
    ) -> tuple:
        vp = viewport or ViewportState()
        crop_w = vp.crop_width if vp.crop_width is not None else float(display.logical_width)
        crop_h = vp.crop_height if vp.crop_height is not None else float(display.logical_height)
        local_x = logical_x - display.origin_x - vp.crop_x
        local_y = logical_y - display.origin_y - vp.crop_y
        nx = (local_x / crop_w) * vp.scale_max
        ny = (local_y / crop_h) * vp.scale_max
        if not (0.0 <= nx <= vp.scale_max and 0.0 <= ny <= vp.scale_max):
            raise CoordTransformError("Logical point lies outside active crop/display bounds")
        return round(nx, 2), round(ny, 2)

    @staticmethod
    def find_display_for_point(
        logical_x: float, logical_y: float, displays: Sequence[DisplayGeometry]
    ) -> DisplayGeometry:
        for d in displays:
            if (
                d.origin_x <= logical_x < d.origin_x + d.logical_width
                and d.origin_y <= logical_y < d.origin_y + d.logical_height
            ):
                return d
        raise CoordTransformError(f"Point ({logical_x}, {logical_y}) is outside all configured displays")
