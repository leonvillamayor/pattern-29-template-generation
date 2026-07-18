from dataclasses import dataclass

@dataclass(frozen=True)
class TourVariables:
    customer_name: str
    tour_guide_name: str
    tour_date: str          # ISO 8601
    package_type: str       # "premium" | "estandar"
    language: str           # "es" | "en" | "pl"
    city: str               # "Toledo" | "Segovia" | "Avila"