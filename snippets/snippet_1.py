def render(template: str, session: dict) -> str:
    for key, value in session.items():
        template = template.replace(f"[{key}]", value)
    return template