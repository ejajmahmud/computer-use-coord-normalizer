"""CLI for Computer Use Coord Normalizer."""
import argparse
import json
from typing import List, Optional
from .core import CoordNormalizer, CoordTransformError, DisplayGeometry, ViewportState


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Map normalized [0..1000] VLM coords to multi-DPI screen coords")
    parser.add_argument("--x", type=float, default=500.0, help="Normalized X [0..1000]")
    parser.add_argument("--y", type=float, default=500.0, help="Normalized Y [0..1000]")
    parser.add_argument("--width", type=int, default=1920, help="Display logical width")
    parser.add_argument("--height", type=int, default=1080, help="Display logical height")
    parser.add_argument("--dpi-scale", type=float, default=2.0, help="Display DPI scale factor")
    parser.add_argument("--scroll-y", type=float, default=0.0, help="Viewport vertical scroll offset")
    parser.add_argument("--margin", type=float, default=4.0, help="Safe edge clamp margin in px")
    args = parser.parse_args(argv)

    try:
        disp = DisplayGeometry("primary", 0, 0, args.width, args.height, args.dpi_scale)
        vp = ViewportState(scroll_y=args.scroll_y)
        pt = CoordNormalizer().to_screen_logical(args.x, args.y, disp, viewport=vp, clamp_margin=args.margin)
        print(json.dumps({
            "displayId": pt.display_id,
            "logical": [pt.logical_x, pt.logical_y],
            "physical": [pt.physical_x, pt.physical_y],
            "document": [pt.document_x, pt.document_y],
            "clamped": pt.clamped,
        }, indent=2))
        return 0
    except CoordTransformError as exc:
        print(json.dumps({"error": str(exc)}, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
