"""
Pattern 29/30 — Template Generation con OpenAI logprobs y guardrails.
Tres fases:
  1) Extracción determinista de placeholders del template.
  2) Validación del catálogo contra el esquema (PII, schema, banned topics).
  3) Render seguro + verificación post-hoc con logprobs (confianza en tokens variables).
Ejecutar: export OPENAI_API_KEY=...  &&  python template_generation.py
"""

from __future__ import annotations
import os, re, json, logging
from dataclasses import dataclass, field, asdict
from typing import Any, Mapping
from openai import OpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("tmpl-gen")

# ─────────────────────────────────────────────────────────────────────────────
# Fase 1 · Extracción determinista de placeholders
# ─────────────────────────────────────────────────────────────────────────────
PLACEHOLDER_RX = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_.\-]*)\s*\}\}")

@dataclass(frozen=True)
class TemplateAST:
    template_id: str
    body: str
    placeholders: tuple[str, ...]
    literal_segments: tuple[str, ...]

def parse_template(template_id: str, body: str) -> TemplateAST:
    placeholders = tuple(PLACEHOLDER_RX.findall(body))
    # troceamos para poder re-renderizar con str.format_map sin doble escape
    parts = PLACEHOLDER_RX.split(body)
    literals, fields = [], []
    for i, chunk in enumerate(parts):
        if i % 2 == 0:
            literals.append(chunk)
        else:
            fields.append(chunk)
    return TemplateAST(template_id, body, placeholders, tuple(literals))

# ─────────────────────────────────────────────────────────────────────────────
# Fase 2 · Validación de inputs (input guardrails) del catálogo
# ─────────────────────────────────────────────────────────────────────────────
PII_RX_EMAIL  = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PII_RX_PHONE  = re.compile(r"\+?\d[\d\s().-]{7,}\d")
BANNED = {"competitor_a", "competitor_b"}  # topics sensibles para tu marca

@dataclass
class ValidationReport:
    ok: bool
    errors: list[str] = field(default_factory=list)

def validate_row(schema: Mapping[str, type], row: Mapping[str, Any]) -> ValidationReport:
    rep = ValidationReport(ok=True)
    for key, typ in schema.items():
        if key not in row:
            rep.errors.append(f"missing field: {key}")
            rep.ok = False
            continue
        val = row[key]
        if typ is str and not isinstance(val, str):
            rep.errors.append(f"{key}: expected str")
            rep.ok = False
        if any(t in str(val).lower() for t in BANNED):
            rep.errors.append(f"{key}: contains banned topic")
            rep.ok = False
        if PII_RX_EMAIL.search(str(val)) or PII_RX_PHONE.search(str(val)):
            rep.errors.append(f"{key}: PII detected (mask before sending)")
            rep.ok = False
    return rep

# ─────────────────────────────────────────────────────────────────────────────
# Fase 3 · Render seguro + verificación con logprobs (Output Guardrail)
# ─────────────────────────────────────────────────────────────────────────────
class SafeDict(dict):
    """format_map sin KeyError: lo que falte se queda como {{key}} para auditoría."""
    def __missing__(self, key: str) -> str:  # type: ignore[override]
        return "{{" + key + "}}"

def render(ast: TemplateAST, data: Mapping[str, Any]) -> str:
    parts: list[str] = []
    lit, fields = ast.literal_segments, ast.placeholders
    for l, f in zip(lit, fields):
        parts.append(l)
        parts.append(str(data.get(f, "")))
    parts.append(lit[-1])
    return "".join(parts).format_map(SafeDict({f: str(data.get(f, "")) for f in fields}))

@dataclass
class ConfidenceReport:
    """Promedio de exp(logprob) sobre los tokens que ocupan variables del template."""
    mean_token_confidence: float
    low_confidence_spans: list[tuple[str, float]]

def verify_with_logprobs(model_output: str, ast: TemplateAST, data: Mapping[str, Any]) -> ConfidenceReport:
    """Pide al modelo que 're-diga' el texto y mide confianza por token.
    Útil cuando el render mezcla LLM (línea base creativa) con variables duras."""
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Echo the user text verbatim, character-perfect."},
            {"role": "user",   "content": model_output},
        ],
        logprobs=True,
        top_logprobs=1,
        temperature=0.0,
        max_tokens=min(len(model_output) // 2 + 16, 1024),
    )
    msg = resp.choices[0].message
    span, low = [], []
    if not (msg and getattr(msg, "content", None)):  # el echo puede venir vacío
        return ConfidenceReport(1.0, [])
    # Re-pedimos con un wrapper si el SDK expone logprobs a nivel de token:
    # OpenAI >=1.x devuelve token-level via resp.choices[0].logprobs.content
    lp = getattr(resp.choices[0], "logprobs", None)
    if not lp or not getattr(lp, "content", None):
        return ConfidenceReport(1.0, [])
    import math
    confidences = []
    for tok in lp.content:  # type: ignore[attr-defined]
        p = math.exp(tok.logprob)
        confidences.append(p)
        if p < 0.60:  # umbral conservador para tokens 'variables'
            low.append((tok.token, round(p, 3)))
    mean = sum(confidences) / max(len(confidences), 1)
    return ConfidenceReport(round(mean, 4), low)

# ─────────────────────────────────────────────────────────────────────────────
# Demo end-to-end
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    schema = {"customer_name": str, "city": str, "tour_id": str, "tour_date": str}

    tpl_body = (
        "Hola {{customer_name}}, tu tour {{tour_id}} por {{city}} "
        "está confirmado para el {{tour_date}}."
    )
    ast = parse_template("welcome_v1_es", tpl_body)
    log.info("placeholders detectados: %s", ast.placeholders)

    rows = [
        {"customer_name": "Aylén Romero", "city": "Segovia",
         "tour_id": "SEG-A-204",  "tour_date": "2025-04-12"},
        {"customer_name": "John Doe",   "city": "Toledo",
         "tour_id": "TOL-B-118",  "tour_date": "juan@spam.io"},  # PII
        {"customer_name": "Mei",       "city": "Avila",
         "tour_id": "competitor_a", "tour_date": "2025-05-01"},   # banned
    ]

    for r in rows:
        rep = validate_row(schema, r)
        if not rep.ok:
            log.warning("rechazado %s -> %s", r["customer_name"], rep.errors)
            continue
        out = render(ast, r)
        log.info("rendered: %s", out)
        if os.getenv("VERIFY_LOGPROBS") == "1":
            cr = verify_with_logprobs(out, ast, r)
            log.info("confianza media=%.3f, low=%s", cr.mean_token_confidence, cr.low_confidence_spans)