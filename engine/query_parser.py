"""Map a free-text request to preference adjustments.

Recognized keywords change feature weights, turn on the portability preference,
or set a brand / form preference. Remaining words are passed to BM25 search.
"""
import re

from .search import tokenize

RULES = [
    # (regex, weight boosts, label shown to the user)
    (r"\b(gam(e|es|ing)|fps|esports|steam)\b", {"gpu": .15}, "gaming"),
    (r"\b(video|edit(ing)?|premiere|davinci|render(ing)?|blender|3d|photoshop|lightroom|design)\b",
     {"cpu_multi": .10, "gpu": .05, "ram": .05}, "content creation"),
    (r"\b(cod(e|ing)|programming|developer|compil(e|ing)|software)\b", {"cpu_multi": .08, "ram": .07}, "programming"),
    (r"\b(machine learning|deep learning|ml|ai|cuda|llm|pytorch)\b", {"gpu": .12, "ram": .05}, "AI / ML"),
    (r"\b(oled|display|screen|colou?r)\b", {"display": .10}, "display quality"),
    (r"\b(storage|files|space)\b", {"storage": .07}, "storage"),
    (r"\b(multitask(ing)?|tabs|chrome)\b", {"ram": .07}, "multitasking"),
]
PORTABLE = r"\b(light(weight)?|portable|travel(ing)?|thin|carry|commut(e|ing)|battery|campus|class(es)?)\b"
BRANDS = {"apple": "Apple", "mac": "Apple", "macbook": "Apple", "asus": "ASUS", "rog": "ASUS", "lenovo": "Lenovo",
          "hp": "HP", "dell": "Dell", "alienware": "Alienware", "acer": "Acer", "msi": "MSI", "razer": "Razer",
          "microsoft": "Microsoft", "surface": "Microsoft", "samsung": "Samsung", "gigabyte": "Gigabyte"}
FORMS = {"laptop": "laptop", "notebook": "laptop", "desktop": "desktop", "tower": "desktop", "pc build": "desktop"}


def parse(text):
    text = (text or "").lower()
    boosts, matched = {}, []
    consumed = set()
    for pattern, add, label in RULES:
        found = re.findall(pattern, text)
        if found:
            matched.append(label)
            for k, v in add.items():
                boosts[k] = boosts.get(k, 0) + v
            for m in re.finditer(pattern, text):
                consumed.update(tokenize(m.group()))
    portable = bool(re.search(PORTABLE, text))
    if portable:
        matched.append("portability")
        consumed.update(tokenize(" ".join(m.group() for m in re.finditer(PORTABLE, text))))
    brands = sorted({b for w, b in BRANDS.items() if re.search(rf"\b{w}\b", text)})
    form = next((f for w, f in FORMS.items() if re.search(rf"\b{w}\b", text)), None)
    terms = [t for t in tokenize(text) if t not in consumed and t not in BRANDS and t not in FORMS]
    return {"boosts": boosts, "portable": portable, "brands": brands, "form": form,
            "terms": terms, "matched": matched}
