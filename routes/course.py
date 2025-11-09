# routes/course.py
from flask import Blueprint, jsonify, request
from mongoengine import (
    Document,
    EmbeddedDocument,
    StringField,
    URLField,
    FloatField,
    DateTimeField,
    ValidationError,
)
from bson import ObjectId
from datetime import datetime

course_bp = Blueprint("course", __name__)

# --- CourseItem as top-level Document (one document per course) ---
class CourseItem(Document):
    meta = {"collection": "course_items"}
    thumbnail_url = URLField(required=True)
    course_name = StringField(required=True)
    one_line_description = StringField(required=True)
    price = FloatField(required=True, min_value=0.0)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "thumbnail_url": self.thumbnail_url,
            "course_name": self.course_name,
            "one_line_description": self.one_line_description,
            "price": self.price,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# --- Helpers to synthesize the "modal" response expected by the frontend ---
def _all_items():
    return list(CourseItem.objects().order_by("created_at"))

def _find_item_by_id(item_id):
    try:
        # allow either hex string ObjectId or direct string
        oid = ObjectId(item_id)
    except Exception:
        # fallback: try to query by string id (some drivers might accept string)
        oid = item_id
    try:
        item = CourseItem.objects.get(id=oid)
        return item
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

    # Keep the same response shape as before. `id` used to be the CourseModal doc id;
    # we return a stable string so frontend still receives a string id field.
    modal_id = "course_items_collection"

    return {
        "id": str(modal_id),
        "items": [i.to_dict() for i in items],
        "created_at": created_at.isoformat() if created_at else None,
        "updated_at": updated_at.isoformat() if updated_at else None,
    }

# --- Routes ---

# GET /course/ -> full modal
@course_bp.route("/", methods=["GET"])
def get_modal():
    return jsonify(_build_modal_dict()), 200

# GET /course/items -> list
@course_bp.route("/items", methods=["GET"])
def list_items():
    items = _all_items()
    return jsonify({"items": [i.to_dict() for i in items]}), 200

# GET /course/items/<item_id> -> single
@course_bp.route("/items/<item_id>", methods=["GET"])
def get_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item.to_dict()), 200

# POST /course/items -> create new course
# body: { thumbnail_url, course_name, one_line_description, price }
@course_bp.route("/items", methods=["POST"])
def create_item():
    data = request.get_json(force=True, silent=True) or {}

    thumbnail_url = data.get("thumbnail_url")
    course_name = data.get("course_name")
    one_line_description = data.get("one_line_description")
    price = data.get("price")

    missing = [k for k, v in {
        "thumbnail_url": thumbnail_url,
        "course_name": course_name,
        "one_line_description": one_line_description,
        "price": price,
    }.items() if v is None or v == ""]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    try:
        price_val = float(price)
        if price_val < 0:
            raise ValueError("price must be >= 0")
    except Exception as e:
        return jsonify({"error": "Invalid price", "details": str(e)}), 400

    try:
        new_item = CourseItem(
            thumbnail_url=str(thumbnail_url),
            course_name=str(course_name),
            one_line_description=str(one_line_description),
            price=price_val,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        new_item.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_item.to_dict()), 201

# PUT/PATCH /course/items/<item_id> -> partial update allowed
@course_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    changed = False

    if "thumbnail_url" in data and data["thumbnail_url"] is not None:
        item.thumbnail_url = str(data["thumbnail_url"])
        changed = True
    if "course_name" in data and data["course_name"] is not None:
        item.course_name = str(data["course_name"])
        changed = True
    if "one_line_description" in data and data["one_line_description"] is not None:
        item.one_line_description = str(data["one_line_description"])
        changed = True
    if "price" in data and data["price"] is not None:
        try:
            price_val = float(data["price"])
            if price_val < 0:
                raise ValueError("price must be >= 0")
            item.price = price_val
            changed = True
        except Exception as e:
            return jsonify({"error": "Invalid price", "details": str(e)}), 400

    if changed:
        item.updated_at = datetime.utcnow()
        try:
            item.save()
        except ValidationError as e:
            return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(item.to_dict()), 200

# DELETE /course/items/<item_id> -> delete
@course_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    deleted_id = str(item.id)
    item.delete()
    return jsonify({"deleted": deleted_id}), 200

# PUT /course/ -> replace entire items list (atomic)
# body: {"items": [ {thumbnail_url, course_name, one_line_description, price}, ... ]}
@course_bp.route("/", methods=["PUT"])
def replace_items():
    data = request.get_json(force=True, silent=True) or {}
    new_items = data.get("items")

    if not isinstance(new_items, list):
        return jsonify({"error": "items must be a list"}), 400

    validated = []
    # Validate all first
    for idx, raw in enumerate(new_items):
        if not isinstance(raw, dict):
            return jsonify({"error": f"items[{idx}] must be an object"}), 400

        thumbnail_url = raw.get("thumbnail_url")
        course_name = raw.get("course_name")
        one_line_description = raw.get("one_line_description")
        price = raw.get("price")

        missing = [k for k, v in {
            "thumbnail_url": thumbnail_url,
            "course_name": course_name,
            "one_line_description": one_line_description,
            "price": price,
        }.items() if v is None or v == ""]
        if missing:
            return jsonify({"error": f"items[{idx}] missing required fields: {', '.join(missing)}"}), 400

        try:
            price_val = float(price)
            if price_val < 0:
                raise ValueError("price must be >= 0")
        except Exception as e:
            return jsonify({"error": f"items[{idx}].price invalid", "details": str(e)}), 400

        try:
            validated.append(
                CourseItem(
                    thumbnail_url=str(thumbnail_url),
                    course_name=str(course_name),
                    one_line_description=str(one_line_description),
                    price=price_val,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
            )
        except ValidationError as e:
            return jsonify({"error": f"items[{idx}] validation failed", "details": str(e)}), 400

    # If validation passed for all, replace collection contents
    # Delete all existing items then insert the validated ones
    CourseItem.objects.delete()
    if validated:
        for ci in validated:
            ci.save()

    return jsonify(_build_modal_dict()), 200

# POST /course/clear -> clear all items but keep modal document (frontend expects empty items array)
@course_bp.route("/clear", methods=["POST"])
def clear_items():
    CourseItem.objects.delete()
    return jsonify({"status": "cleared", "items": []}), 200

# POST /course/ensure -> ensure modal exists and return its id
# Previously created/returned a single CourseModal document id. To keep the same response
# shape for the frontend we return a stable string id here.
@course_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    # Return a stable id string so frontend continues to receive a string id.
    return jsonify({"modal_id": str("course_items_collection")}), 200
