# routes/faculty.py
from flask import Blueprint, jsonify, request
from mongoengine import (
    Document,
    EmbeddedDocument,
    StringField,
    URLField,
    EmbeddedDocumentListField,
    DateTimeField,
    ObjectIdField,
    ValidationError,
)
from bson import ObjectId
from datetime import datetime

faculty_bp = Blueprint("faculty", __name__)

class FacultyItem(EmbeddedDocument):
    id = ObjectIdField(required=True, default=ObjectId)
    name = StringField(required=True)
    title = StringField(required=True)
    one_line_description = StringField(required=True)
    full_description = StringField(required=True)
    image_url = URLField(required=True)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "name": self.name,
            "title": self.title,
            "one_line_description": self.one_line_description,
            "full_description": self.full_description,
            "image_url": self.image_url,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

class FacultyModal(Document):
    items = EmbeddedDocumentListField(FacultyItem)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {"collection": "faculty_modal"}

    def to_dict(self):
        return {
            "id": str(self.id),
            "items": [i.to_dict() for i in self.items],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

def _ensure_modal_exists():
    modal = FacultyModal.objects().first()
    if not modal:
        modal = FacultyModal(items=[])
        modal.save()
    return modal

def _find_item_by_id(modal, item_id):
    try:
        oid = ObjectId(item_id)
    except Exception:
        return None, None
    for idx, it in enumerate(modal.items):
        if it.id == oid:
            return it, idx
    return None, None

# GET /faculty/ -> entire modal document
@faculty_bp.route("/", methods=["GET"])
def get_modal():
    modal = _ensure_modal_exists()
    return jsonify(modal.to_dict()), 200

# GET /faculty/items -> list of faculty
@faculty_bp.route("/items", methods=["GET"])
def list_items():
    modal = _ensure_modal_exists()
    items = [i.to_dict() for i in modal.items]
    return jsonify({"items": items}), 200

# GET /faculty/items/<item_id> -> single faculty
@faculty_bp.route("/items/<item_id>", methods=["GET"])
def get_item(item_id):
    modal = _ensure_modal_exists()
    item, _ = _find_item_by_id(modal, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item.to_dict()), 200

# POST /faculty/items -> create new faculty
# body: { name, title, one_line_description, full_description, image_url }
@faculty_bp.route("/items", methods=["POST"])
def create_item():
    modal = _ensure_modal_exists()
    data = request.get_json(force=True, silent=True) or {}

    name = data.get("name")
    title = data.get("title")
    one_line_description = data.get("one_line_description")
    full_description = data.get("full_description")
    image_url = data.get("image_url")

    required_fields = {
        "name": name,
        "title": title,
        "one_line_description": one_line_description,
        "full_description": full_description,
        "image_url": image_url,
    }

    missing = [k for k, v in required_fields.items() if not v]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    try:
        new_item = FacultyItem(
            name=str(name),
            title=str(title),
            one_line_description=str(one_line_description),
            full_description=str(full_description),
            image_url=str(image_url),
        )
        modal.items.append(new_item)
        modal.updated_at = datetime.utcnow()
        modal.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_item.to_dict()), 201

# PUT/PATCH /faculty/items/<item_id> -> update existing faculty (partial allowed)
@faculty_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_item(item_id):
    modal = _ensure_modal_exists()
    item, idx = _find_item_by_id(modal, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    changed = False

    for field in ["name", "title", "one_line_description", "full_description", "image_url"]:
        if field in data and data[field] is not None:
            setattr(item, field, str(data[field]))
            changed = True

    if changed:
        item.updated_at = datetime.utcnow()
        modal.items[idx] = item
        modal.updated_at = datetime.utcnow()
        modal.save()

    return jsonify(item.to_dict()), 200

# DELETE /faculty/items/<item_id> -> delete a faculty
@faculty_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    modal = _ensure_modal_exists()
    _, idx = _find_item_by_id(modal, item_id)
    if idx is None:
        return jsonify({"error": "Item not found"}), 404

    removed = modal.items.pop(idx)
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify({"deleted": str(removed.id)}), 200

# PUT /faculty/ -> replace entire list (atomic)
# body: {"items": [ {name, title, one_line_description, full_description, image_url}, ... ]}
@faculty_bp.route("/", methods=["PUT"])
def replace_items():
    modal = _ensure_modal_exists()
    data = request.get_json(force=True, silent=True) or {}
    new_items = data.get("items")

    if not isinstance(new_items, list):
        return jsonify({"error": "items must be a list"}), 400

    validated = []
    for idx, raw in enumerate(new_items):
        if not isinstance(raw, dict):
            return jsonify({"error": f"items[{idx}] must be an object"}), 400

        required_fields = ["name", "title", "one_line_description", "full_description", "image_url"]
        missing = [f for f in required_fields if not raw.get(f)]
        if missing:
            return jsonify({"error": f"items[{idx}] missing fields: {', '.join(missing)}"}), 400

        try:
            validated.append(
                FacultyItem(
                    name=str(raw["name"]),
                    title=str(raw["title"]),
                    one_line_description=str(raw["one_line_description"]),
                    full_description=str(raw["full_description"]),
                    image_url=str(raw["image_url"]),
                )
            )
        except ValidationError as e:
            return jsonify({"error": "Validation failed", "details": str(e)}), 400

    modal.items = validated
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify(modal.to_dict()), 200

# POST /faculty/clear -> clear all items but keep modal
@faculty_bp.route("/clear", methods=["POST"])
def clear_items():
    modal = _ensure_modal_exists()
    modal.items = []
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify({"status": "cleared", "items": []}), 200

# POST /faculty/ensure -> ensure modal exists and return id
@faculty_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    modal = _ensure_modal_exists()
    return jsonify({"modal_id": str(modal.id)}), 200
