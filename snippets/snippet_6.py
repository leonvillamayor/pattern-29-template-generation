import re

PLACEHOLDER_RE = re.compile(r"\[[A-Z_][A-Z0-9_]*\]")

def render(template: str, v: TourVariables) -> str:
    rendered = (template
        .replace("[CUSTOMER_NAME]", v.customer_name)
        .replace("[TOUR_GUIDE]",   v.tour_guide_name)
        .replace("[FECHA_TOUR]",   v.tour_date)
        .replace("[CIUDAD]",       v.city))
    leftovers = PLACEHOLDER_RE.findall(rendered)
    if leftovers:
        raise ValueError(f"Placeholders sin resolver: {leftovers}")
    return rendered