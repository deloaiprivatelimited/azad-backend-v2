# routes/pyq.py
from flask import Blueprint, jsonify, request
from mongoengine import (
    Document,
    StringField,
    IntField,
    URLField,
    ListField,
    DateTimeField,
    ValidationError,
)
from bson import ObjectId
from datetime import datetime

pyq_bp = Blueprint("pyq", __name__)

# --- PYQItem as top-level Document (one document per PYQ entry) ---
class PYQItem(Document):
    meta = {"collection": "pyq_items"}
    category = StringField(required=True)
    year = IntField(required=True, min_value=1900, max_value=datetime.now().year + 1)
    name = StringField(required=True)
    language = StringField(required=True)
    pdf_url = URLField(required=True)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "category": self.category,
            "year": self.year,
            "name": self.name,
            "language": self.language,
            "pdf_url": self.pdf_url,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# --- Helpers to synthesize the "modal" response expected by the frontend ---
def _all_items():
    # order by year descending then name to give a stable default ordering
    return list(PYQItem.objects().order_by("-year", "name"))

def _find_item_by_id(item_id):
    try:
        oid = ObjectId(item_id)
    except Exception:
        oid = item_id
    try:
        return PYQItem.objects.get(id=oid)
    except Exception:
        return None

def _build_modal_dict():
    items = _all_items()
    if items:
        created_at = min((i.created_at for i in items if i.created_at), default=None)
        updated_at = max((i.updated_at for i in items if i.updated_at), default=None)
    else:
        created_at = None
        updated_at = None

    modal_id = "pyq_collection"

    return {
        "id": str(modal_id),
        "items": [i.to_dict() for i in items],
        "created_at": created_at.isoformat() if created_at else None,
        "updated_at": updated_at.isoformat() if updated_at else None,
    }

# --- Routes ---

@pyq_bp.route("/", methods=["GET"])
def get_modal():
    return jsonify(_build_modal_dict()), 200

@pyq_bp.route("/items", methods=["GET"])
def list_items():
    items = _all_items()
    return jsonify({"items": [i.to_dict() for i in items]}), 200

@pyq_bp.route("/items/<item_id>", methods=["GET"])
def get_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item.to_dict()), 200

@pyq_bp.route("/items", methods=["POST"])
def create_item():
    data = request.get_json(force=True, silent=True) or {}

    category = data.get("category")
    year = data.get("year")
    name = data.get("name")
    language = data.get("language")
    pdf_url = data.get("pdf_url")

    missing = [k for k, v in {
        "category": category,
        "year": year,
        "name": name,
        "language": language,
        "pdf_url": pdf_url,
    }.items() if v is None or v == ""]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    try:
        year_val = int(year)
        if year_val < 1900 or year_val > datetime.now().year + 1:
            raise ValueError("Year out of valid range")
    except Exception as e:
        return jsonify({"error": "Invalid year", "details": str(e)}), 400

    try:
        new_item = PYQItem(
            category=str(category),
            year=year_val,
            name=str(name),
            language=str(language),
            pdf_url=str(pdf_url),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        new_item.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_item.to_dict()), 201

@pyq_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    changed = False

    if "category" in data and data["category"] is not None:
        item.category = str(data["category"])
        changed = True
    if "year" in data and data["year"] is not None:
        try:
            year_val = int(data["year"])
            if year_val < 1900 or year_val > datetime.now().year + 1:
                raise ValueError("Year out of valid range")
            item.year = year_val
            changed = True
        except Exception as e:
            return jsonify({"error": "Invalid year", "details": str(e)}), 400
    if "name" in data and data["name"] is not None:
        item.name = str(data["name"])
        changed = True
    if "language" in data and data["language"] is not None:
        item.language = str(data["language"])
        changed = True
    if "pdf_url" in data and data["pdf_url"] is not None:
        item.pdf_url = str(data["pdf_url"])
        changed = True

    if changed:
        item.updated_at = datetime.utcnow()
        try:
            item.save()
        except ValidationError as e:
            return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(item.to_dict()), 200

@pyq_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    deleted_id = str(item.id)
    item.delete()
    return jsonify({"deleted": deleted_id}), 200

@pyq_bp.route("/", methods=["PUT"])
def replace_items():
    data = request.get_json(force=True, silent=True) or {}
    new_items = data.get("items")

    if not isinstance(new_items, list):
        return jsonify({"error": "items must be a list"}), 400

    validated = []
    for idx, raw in enumerate(new_items):
        if not isinstance(raw, dict):
            return jsonify({"error": f"items[{idx}] must be an object"}), 400

        category = raw.get("category")
        year = raw.get("year")
        name = raw.get("name")
        language = raw.get("language")
        pdf_url = raw.get("pdf_url")

        missing = [k for k, v in {
            "category": category,
            "year": year,
            "name": name,
            "language": language,
            "pdf_url": pdf_url,
        }.items() if v is None or v == ""]
        if missing:
            return jsonify({"error": f"items[{idx}] missing required fields: {', '.join(missing)}"}), 400

        try:
            year_val = int(year)
            if year_val < 1900 or year_val > datetime.now().year + 1:
                raise ValueError("Year out of valid range")
        except Exception as e:
            return jsonify({"error": f"items[{idx}].year invalid", "details": str(e)}), 400

        try:
            validated.append(
                PYQItem(
                    category=str(category),
                    year=year_val,
                    name=str(name),
                    language=str(language),
                    pdf_url=str(pdf_url),
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
            )
        except ValidationError as e:
            return jsonify({"error": f"items[{idx}] validation failed", "details": str(e)}), 400

    # Replace collection: delete all existing then insert validated ones
    PYQItem.objects.delete()
    for pi in validated:
        pi.save()

    return jsonify(_build_modal_dict()), 200

@pyq_bp.route("/clear", methods=["POST"])
def clear_items():
    PYQItem.objects.delete()
    return jsonify({"status": "cleared", "items": []}), 200

@pyq_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    return jsonify({"modal_id": str("pyq_collection")}), 200

@pyq_bp.route("/items/filter", methods=["GET"])
def filter_items():
    """
    Supported query params:
      - category=<string>            exact match (case-insensitive)
      - year=<int>                   exact year
      - year_min=<int>               inclusive lower bound
      - year_max=<int>               inclusive upper bound
      - name=<string>                substring match (case-insensitive)
      - language=<string>            exact match (case-insensitive)
      - sort=<field>[:asc|:desc]     supports "year" or "name" (default: year:desc)
      - limit=<int>                  pagination limit (default 50, max 500)
      - offset=<int>                 pagination offset (default 0)
    """
    qs = request.args

    category = qs.get("category")
    year = qs.get("year")
    year_min = qs.get("year_min")
    year_max = qs.get("year_max")
    name = qs.get("name")
    language = qs.get("language")

    sort_raw = qs.get("sort", "year:desc")
    limit_raw = qs.get("limit", "50")
    offset_raw = qs.get("offset", "0")

    # Validate/parse numeric params
    try:
        year_val = int(year) if year is not None and year != "" else None
    except ValueError:
        return jsonify({"error": "Invalid year"}), 400

    try:
        year_min_val = int(year_min) if year_min is not None and year_min != "" else None
    except ValueError:
        return jsonify({"error": "Invalid year_min"}), 400

    try:
        year_max_val = int(year_max) if year_max is not None and year_max != "" else None
    except ValueError:
        return jsonify({"error": "Invalid year_max"}), 400

    try:
        limit = int(limit_raw)
        offset = int(offset_raw)
        if limit < 1:
            raise ValueError("limit must be >= 1")
        if offset < 0:
            raise ValueError("offset must be >= 0")
        if limit > 500:
            limit = 500
    except Exception as e:
        return jsonify({"error": "Invalid pagination params", "details": str(e)}), 400

    # Parse sort
    try:
        sort_parts = sort_raw.split(":")
        sort_field = sort_parts[0]
        sort_dir = sort_parts[1].lower() if len(sort_parts) > 1 else "desc"
        if sort_field not in ("year", "name"):
            raise ValueError("unsupported sort field")
        if sort_dir not in ("asc", "desc"):
            raise ValueError("unsupported sort direction")
    except Exception as e:
        return jsonify({"error": "Invalid sort param", "details": str(e)}), 400

    # Load all items and filter in-memory to preserve semantics
    items = _all_items()

    def matches(it):
        if category and (not it.category or it.category.lower() != category.lower()):
            return False
        if language and (not it.language or it.language.lower() != language.lower()):
            return False
        if year_val is not None and it.year != year_val:
            return False
        if year_min_val is not None and it.year < year_min_val:
            return False
        if year_max_val is not None and it.year > year_max_val:
            return False
        if name and (not it.name or name.lower() not in it.name.lower()):
            return False
        return True

    filtered = [it for it in items if matches(it)]

    # Sort
    reverse = sort_dir == "desc"
    if sort_field == "year":
        filtered.sort(key=lambda x: x.year or 0, reverse=reverse)
    else:  # name
        filtered.sort(key=lambda x: (x.name or "").lower(), reverse=reverse)

    total = len(filtered)

    # Pagination slice
    start = offset
    end = offset + limit
    page_items = filtered[start:end]

    return jsonify({
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [i.to_dict() for i in page_items],
    }), 200
