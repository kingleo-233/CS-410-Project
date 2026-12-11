"""Flask web app: form + ranked results, backed by engine.ranker.

    python app.py            # http://localhost:5000
"""
from flask import Flask, jsonify, render_template, request

from engine.data import load
from engine.filters import OPTIONS
from engine.profiles import USE_CASES
from engine.ranker import recommend

app = Flask(__name__)


def _flag(name):
    return request.args.get(name, "").lower() in ("1", "true", "on", "yes")


@app.get("/")
def index():
    return render_template("index.html", use_cases=USE_CASES, options=OPTIONS)


@app.get("/api/meta")
def meta():
    data = load()
    brands = sorted({i["brand"] for i in data["items"]["laptop"] if i.get("brand")})
    counts = {k: len(v) for k, v in data["items"].items()}
    return jsonify({"use_cases": USE_CASES, "brands": brands, "counts": counts, "source": data["meta"]["source"]})


@app.get("/api/recommend")
def api_recommend():
    try:
        budget = float(request.args.get("budget", ""))
    except ValueError:
        return jsonify({"error": "Enter a budget in dollars."}), 400
    if not 150 <= budget <= 20000:
        return jsonify({"error": "Budget must be between $150 and $20,000."}), 400
    use_case = request.args.get("use_case", "office")
    if use_case not in USE_CASES:
        return jsonify({"error": f"Unknown use case: {use_case}"}), 400
    result = recommend(
        budget, use_case, portable=_flag("portable"), own_peripherals=_flag("own_peripherals"),
        brand=request.args.get("brand") or None, query=request.args.get("q", "")[:300],
        limit=min(30, int(request.args.get("limit", 15))), prefs=request.args,
    )
    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
