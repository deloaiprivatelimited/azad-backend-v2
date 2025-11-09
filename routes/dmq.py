# routes/dmq.py
from flask import Blueprint, jsonify, request
from mongoengine import (
    Document,
    StringField,
    DateTimeField,
    ValidationError,
)
from bson import ObjectId
from datetime import datetime

dmq_bp = Blueprint("dmq", __name__)

# --- DMQItem as top-level Document (one document per DMQ entry) ---
class DMQItem(Document):
    meta = {"collection": "dmq_items"}
    date_time = DateTimeField(required=True)   # event / question datetime
    category = StringField(required=True)
    question = StringField(required=True)
    answer = StringField(required=True)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "date_time": self.date_time.isoformat() if self.date_time else None,
            "category": self.category,
            "question": self.question,
            "answer": self.answer,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# --- Helpers to synthesize the "modal" response expected by the frontend ---
def _all_items():
    # order by date_time to preserve a sensible default ordering
    return list(DMQItem.objects().order_by("date_time"))

def _find_item_by_id(item_id):
    # accept ObjectId hex string or raw string; try conversion first
    try:
        oid = ObjectId(item_id)
    except Exception:
        oid = item_id
    try:
        return DMQItem.objects.get(id=oid)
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

    modal_id = "dmq_collection"

    return {
        "id": str(modal_id),
        "items": [i.to_dict() for i in items],
        "created_at": created_at.isoformat() if created_at else None,
        "updated_at": updated_at.isoformat() if updated_at else None,
    }

def _parse_iso_datetime(value):
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValueError("date_time must be an ISO8601 string or a datetime")
    try:
        return datetime.fromisoformat(value)
    except Exception:
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, fmt)
            except Exception:
                continue
    raise ValueError("unable to parse date_time; expected ISO8601 string")

# --- Routes ---

@dmq_bp.route("/", methods=["GET"])
def get_modal():
    return jsonify(_build_modal_dict()), 200

@dmq_bp.route("/items", methods=["GET"])
def list_items():
    items = _all_items()
    return jsonify({"items": [i.to_dict() for i in items]}), 200

@dmq_bp.route("/items/<item_id>", methods=["GET"])
def get_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item.to_dict()), 200

@dmq_bp.route("/items", methods=["POST"])
def create_item():
    data = request.get_json(force=True, silent=True) or {}

    date_time_raw = data.get("date_time")
    category = data.get("category")
    question = data.get("question")
    answer = data.get("answer")

    missing = [k for k, v in {
        "date_time": date_time_raw,
        "category": category,
        "question": question,
        "answer": answer,
    }.items() if v is None or v == ""]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    try:
        date_time_val = _parse_iso_datetime(date_time_raw)
    except ValueError as e:
        return jsonify({"error": "Invalid date_time", "details": str(e)}), 400

    try:
        new_item = DMQItem(
            date_time=date_time_val,
            category=str(category),
            question=str(question),
            answer=str(answer),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        new_item.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_item.to_dict()), 201

@dmq_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    changed = False

    if "date_time" in data and data["date_time"] is not None:
        try:
            item.date_time = _parse_iso_datetime(data["date_time"])
            changed = True
        except ValueError as e:
            return jsonify({"error": "Invalid date_time", "details": str(e)}), 400
    if "category" in data and data["category"] is not None:
        item.category = str(data["category"])
        changed = True
    if "question" in data and data["question"] is not None:
        item.question = str(data["question"])
        changed = True
    if "answer" in data and data["answer"] is not None:
        item.answer = str(data["answer"])
        changed = True

    if changed:
        item.updated_at = datetime.utcnow()
        try:
            item.save()
        except ValidationError as e:
            return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(item.to_dict()), 200

@dmq_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    deleted_id = str(item.id)
    item.delete()
    return jsonify({"deleted": deleted_id}), 200

@dmq_bp.route("/", methods=["PUT"])
def replace_items():
    data = request.get_json(force=True, silent=True) or {}
    new_items = data.get("items")

    if not isinstance(new_items, list):
        return jsonify({"error": "items must be a list"}), 400

    validated = []
    for idx, raw in enumerate(new_items):
        if not isinstance(raw, dict):
            return jsonify({"error": f"items[{idx}] must be an object"}), 400

        date_time_raw = raw.get("date_time")
        category = raw.get("category")
        question = raw.get("question")
        answer = raw.get("answer")

        missing = [k for k, v in {
            "date_time": date_time_raw,
            "category": category,
            "question": question,
            "answer": answer,
        }.items() if v is None or v == ""]
        if missing:
            return jsonify({"error": f"items[{idx}] missing required fields: {', '.join(missing)}"}), 400

        try:
            date_time_val = _parse_iso_datetime(date_time_raw)
        except ValueError as e:
            return jsonify({"error": f"items[{idx}].date_time invalid", "details": str(e)}), 400

        try:
            validated.append(
                DMQItem(
                    date_time=date_time_val,
                    category=str(category),
                    question=str(question),
                    answer=str(answer),
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
            )
        except ValidationError as e:
            return jsonify({"error": f"items[{idx}] validation failed", "details": str(e)}), 400

    # Replace collection: delete all existing then insert validated ones
    DMQItem.objects.delete()
    for di in validated:
        di.save()

    return jsonify(_build_modal_dict()), 200

@dmq_bp.route("/clear", methods=["POST"])
def clear_items():
    DMQItem.objects.delete()
    return jsonify({"status": "cleared", "items": []}), 200

@dmq_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    return jsonify({"modal_id": str("dmq_collection")}), 200

@dmq_bp.route("/items/by_date", methods=["GET"])
def items_by_date():
    # Query params
    date_raw = request.args.get("date")        # exact calendar date (YYYY-MM-DD)
    start_raw = request.args.get("start")      # start datetime (inclusive)
    end_raw = request.args.get("end")          # end datetime (inclusive)
    category = request.args.get("category")    # optional category filter

    try:
        start_dt = None
        end_dt = None
        if date_raw:
            # treat date as whole day
            d = _parse_iso_datetime(date_raw)
            start_dt = datetime(d.year, d.month, d.day, 0, 0, 0)
            end_dt = datetime(d.year, d.month, d.day, 23, 59, 59, 999999)
        else:
            if start_raw:
                start_dt = _parse_iso_datetime(start_raw)
            if end_raw:
                end_dt = _parse_iso_datetime(end_raw)
    except ValueError as e:
        return jsonify({"error": "Invalid date parameter", "details": str(e)}), 400

    def in_range(dt):
        if start_dt and dt < start_dt:
            return False
        if end_dt and dt > end_dt:
            return False
        return True

    results = []
    for it in _all_items():
        if category and it.category != category:
            continue
        if (start_dt or end_dt):
            if not in_range(it.date_time):
                continue
        results.append(it.to_dict())

    return jsonify({"items": results}), 200
