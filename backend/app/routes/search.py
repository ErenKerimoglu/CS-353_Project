"""Trip search (one-way, round-trip, two-leg), cities, companies.

OWNER: Part B. Endpoints are listed in docs/implementation/PART_B_*.md.
Pattern:

    from flask import jsonify
    from ..auth import role, current_user
    from ..db import q, q1, tx
    from ..errors import ApiError
    from ..validation import get_json, require, int_param

    @bp.get("/example")
    @role("customer")
    def example():
        rows = q("some_query_id", user_id=current_user()["user_id"])
        return jsonify({"items": rows})
"""
from flask import Blueprint

bp = Blueprint("search", __name__, url_prefix="/api")
