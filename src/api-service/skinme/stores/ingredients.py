"""Ingredient rules shared by every product backend.

Backends only fetch candidates. Exclusion (allergies, avoid lists) and scoring
live here so they behave the same whichever store is behind them, and can be
unit-tested without a database.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Canonical name -> spellings seen on INCI labels.
SYNONYMS: dict[str, list[str]] = {
    "ubiquinone": ["ubiquinone", "coenzyme q10", "coq10"],
    "retinol": [
        "retinol",
        "retinyl palmitate",
        "retinyl acetate",
        "retinal",
        "retinaldehyde",
        "hydroxypinacolone retinoate",
    ],
    "niacinamide": ["niacinamide", "nicotinamide", "vitamin b3"],
    "vitamin c": [
        "ascorbic acid",
        "l-ascorbic acid",
        "sodium ascorbyl phosphate",
        "magnesium ascorbyl phosphate",
        "ascorbyl glucoside",
        "3-o-ethyl ascorbic acid",
        "tetrahexyldecyl ascorbate",
    ],
    "hyaluronic acid": ["hyaluronic acid", "sodium hyaluronate", "hydrolyzed hyaluronic acid"],
    "salicylic acid": ["salicylic acid", "betaine salicylate"],
    "glycolic acid": ["glycolic acid"],
    "lactic acid": ["lactic acid"],
    "mandelic acid": ["mandelic acid"],
    "azelaic acid": ["azelaic acid", "potassium azeloyl diglycinate"],
    "ceramides": [
        "ceramide np",
        "ceramide ap",
        "ceramide eop",
        "ceramide ns",
        "ceramide eos",
        "ceramide 3",
        "ceramide 1",
        "ceramide 6 ii",
    ],
    "peptides": [
        "palmitoyl tripeptide-1",
        "palmitoyl tetrapeptide-7",
        "acetyl hexapeptide-8",
        "palmitoyl pentapeptide-4",
        "copper tripeptide-1",
        "acetyl tetrapeptide-5",
        "dipeptide diaminobutyroyl benzylamide diacetate",
    ],
    "caffeine": ["caffeine"],
    "vitamin k": ["phytonadione", "vitamin k"],
    "zinc": ["zinc pca", "zinc gluconate", "zinc oxide"],
    "centella": ["centella asiatica extract", "madecassoside", "asiaticoside", "centella asiatica leaf extract"],
    "panthenol": ["panthenol", "provitamin b5"],
    "squalane": ["squalane"],
    "tranexamic acid": ["tranexamic acid"],
    "benzoyl peroxide": ["benzoyl peroxide"],
    "sulfur": ["sulfur"],
    "allantoin": ["allantoin"],
    "glycerin": ["glycerin"],
    "fragrance": ["fragrance", "parfum", "linalool", "limonene", "citronellol", "geraniol"],
    "alcohol": ["alcohol denat.", "alcohol denat", "sd alcohol", "ethanol"],
}

# Bases and fillers: present in most formulas, carry no signal when comparing two products.
FILLERS = {
    "water",
    "aqua",
    "water/aqua/eau",
    "aqua/water/eau",
    "eau",
    "glycerin",
    "butylene glycol",
    "propanediol",
    "phenoxyethanol",
    "ethylhexylglycerin",
    "caprylyl glycol",
    "1,2-hexanediol",
    "disodium edta",
    "tetrasodium edta",
    "carbomer",
    "xanthan gum",
    "sodium hydroxide",
    "citric acid",
    "potassium sorbate",
    "sodium benzoate",
    "dimethicone",
    "cetearyl alcohol",
    "tocopherol",
    "pentylene glycol",
    "hydroxyethylcellulose",
    "trisodium ethylenediamine disuccinate",
}

_SPLIT = re.compile(r",(?![^(]*\))")  # split on commas that are not inside parentheses
_NOISE = re.compile(r"\s*\*+\s*|\s+\(.*?\)\s*$|^ingredients:\s*|^active ingredients?:\s*", re.I)


def normalize(name: str) -> str:
    return re.sub(r"\s+", " ", _NOISE.sub("", name.strip().lower())).strip(" .;")


def parse_inci(text: str | None) -> list[str]:
    """Split an INCI label into normalized ingredient names, keeping label order."""
    if not text:
        return []
    seen, out = set(), []
    for part in _SPLIT.split(text.replace(";", ",")):
        name = normalize(part)
        if name and len(name) < 80 and name not in seen:
            seen.add(name)
            out.append(name)
    return out


def expand(ingredient: str) -> list[str]:
    """All label spellings for a canonical name, or the name itself."""
    key = normalize(ingredient)
    for canon, spellings in SYNONYMS.items():
        if key == canon or key in spellings:
            return spellings
    return [key]


def canonical(ingredient: str) -> str:
    key = normalize(ingredient)
    for canon, spellings in SYNONYMS.items():
        if key == canon or key in spellings:
            return canon
    return key


def contains(text_lower: str, ingredient: str) -> bool:
    """Word-boundary match of any spelling of `ingredient` in a lowercased label."""
    for s in expand(ingredient):
        if re.search(rf"(?<![a-z0-9]){re.escape(s)}(?![a-z0-9])", text_lower):
            return True
    return False


@dataclass
class Product:
    id: int
    title: str
    brand: str
    category: str
    ingredients: str
    directions: str = ""
    buy_links: list[str] = field(default_factory=list)
    price: float | None = None
    size: str | None = None

    def brief(self, max_ingredients: int = 400) -> dict:
        d = {
            "id": self.id,
            "title": self.title,
            "brand": self.brand,
            "category": self.category,
            "ingredients": self.ingredients[:max_ingredients],
            "buy_links": self.buy_links[:2],
        }
        if self.price is not None:
            d["price_usd"] = self.price
        if self.size:
            d["size"] = self.size
        return d


def excluded_by(product: Product, avoid: list[str]) -> str | None:
    """The first avoided ingredient found in the product, or None if it is safe."""
    label = product.ingredients.lower()
    for a in avoid:
        if a and contains(label, a):
            return a
    return None


def score(product: Product, must: list[str], nice: list[str]) -> int:
    """v1 rule, now per ingredient: +10 per must-have present, +5 per nice-to-have."""
    label = product.ingredients.lower()
    return 10 * sum(contains(label, m) for m in must) + 5 * sum(contains(label, n) for n in nice)


def rank(candidates: list[Product], must: list[str], nice: list[str], avoid: list[str], limit: int = 5) -> list[dict]:
    ranked = []
    for p in candidates:
        if excluded_by(p, avoid):
            continue
        s = score(p, must, nice)
        if s > 0 or not must:
            ranked.append((s, p))
    ranked.sort(key=lambda sp: (-sp[0], len(sp[1].ingredients)))
    return [{**p.brief(), "score": s} for s, p in ranked[:limit]]


# ---------- dupes ----------


def signature(inci: list[str], top_n: int = 12) -> list[str]:
    """What makes a formula itself: the canonical actives plus the first non-filler ingredients."""
    sig: list[str] = []
    for name in inci:
        c = canonical(name)
        if c in SYNONYMS and c not in ("glycerin", "fragrance", "alcohol"):
            if c not in sig:
                sig.append(c)
        elif name not in FILLERS and len(sig) < top_n and name not in sig:
            sig.append(name)
    return sig


def similarity(a_inci: list[str], b_inci: list[str]) -> dict:
    """Position-weighted overlap of two signatures: early ingredients (higher concentration) count more."""
    a, b = signature(a_inci), signature(b_inci)
    if not a or not b:
        return {"score": 0.0, "shared": [], "only_in_original": a, "only_in_candidate": b}
    wa = {n: 1.0 / (1 + i * 0.25) for i, n in enumerate(a)}
    shared = [n for n in a if n in b]
    total = sum(wa.values())
    s = sum(wa[n] for n in shared) / total if total else 0.0
    return {
        "score": round(s, 3),
        "shared": shared,
        "only_in_original": [n for n in a if n not in b],
        "only_in_candidate": [n for n in b if n not in a][:8],
    }
