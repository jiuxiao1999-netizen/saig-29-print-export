import math

from .bleed import placement


def inspect(px, item, threshold, bleed_mode=None):
    pw, ph = px
    w, h = item["width_mm"], item["height_mm"]
    b = item.get("bleed_mm", 0)
    mode = bleed_mode or item.get("bleed_mode", "mirror")
    placed, _ = placement(px, w, h, b, mode)
    # The writer maps the entire processed raster to the physical BleedBox.
    drawn = (w + 2*b, h + 2*b)
    dx, dy = (n * 25.4 / mm for n, mm in zip(placed, drawn))
    minimum = min(dx, dy)
    status = "PASS" if minimum + 1e-10 >= threshold else "WARN" if minimum + 1e-10 >= .75 * threshold else "FAIL"
    deviation = abs(pw * h / (ph * w) - 1) * 100
    safe = max(3, round(.03 * min(w, h)))
    flags = []
    if deviation > 2 + 1e-10:
        flags.append("ASPECT_MISMATCH")
        if status == "PASS":
            status = "WARN"
    inside = min(w, h) > 2 * safe
    if not inside:
        flags.append("SAFE_ZONE_TOO_SMALL")
    return dict(status=status, tier=item["tier"], threshold_dpi=threshold,
                bleed_mode=mode, placed_px=list(placed),
                source_dpi_x=round(pw * 25.4 / w, 4), source_dpi_y=round(ph * 25.4 / h, 4),
                effective_dpi_x=round(dx, 4), effective_dpi_y=round(dy, 4),
                effective_dpi=round(minimum, 4), min_dpi=round(minimum, 4),
                required_px=[math.ceil(n * threshold / 25.4 - 1e-10)
                             for n in (drawn if mode == "cover" else (w, h))],
                actual_px=list(px), aspect_deviation_pct=round(deviation, 4),
                safe_zone_mm=safe, safe_zone_ok=inside, flags=flags)
