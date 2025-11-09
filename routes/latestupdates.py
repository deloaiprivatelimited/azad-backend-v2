# routes/latestupdates.py
from flask import Blueprint, jsonify, request, current_app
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

latestupdates_bp = Blueprint("latestupdates", __name__)

# Embedded item stored inside the single LatestUpdatesModal document
class LatestUpdatesItem(EmbeddedDocument):
    id = ObjectIdField(required=True, default=ObjectId)
    text_content = StringField(required=True)
    redirect_url = URLField(required=False)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "text_content": self.text_content,
            "redirect_url": self.redirect_url,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# Single document that always exists and contains the list of update items
class LatestUpdatesModal(Document):
    items = EmbeddedDocumentListField(LatestUpdatesItem)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {"collection": "latestupdates_modal"}

    def to_dict(self):
        return {
            "id": str(self.id),
            "items": [i.to_dict() for i in self.items],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# Ensure only one modal document exists
def _ensure_modal_exists():
    modal = LatestUpdatesModal.objects().first()
    if not modal:
        modal = LatestUpdatesModal(items=[])
        modal.save()
    return modal

# Utility to find an item by ID
def _find_item_by_id(modal, item_id):
    try:
        oid = ObjectId(item_id)
    except Exception:
        return None, None
    for idx, it in enumerate(modal.items):
        if it.id == oid:
            return it, idx
    return None, None

# --- Routes ---

# GET /latestupdates/
@latestupdates_bp.route("/", methods=["GET"])
def get_modal():
    modal = _ensure_modal_exists()
    return jsonify(modal.to_dict()), 200

# GET /latestupdates/items
@latestupdates_bp.route("/items", methods=["GET"])
def list_items():
    modal = _ensure_modal_exists()
    items = [i.to_dict() for i in modal.items]
    return jsonify({"items": items}), 200

# GET /latestupdates/items/<item_id>
@latestupdates_bp.route("/items/<item_id>", methods=["GET"])
def get_item(item_id):
    modal = _ensure_modal_exists()
    item, _ = _find_item_by_id(modal, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item.to_dict()), 200

# POST /latestupdates/items
@latestupdates_bp.route("/items", methods=["POST"])
def create_item():
    modal = _ensure_modal_exists()
    data = request.get_json(force=True, silent=True) or {}

    text_content = data.get("text_content")
    redirect_url = data.get("redirect_url")

    if not text_content:
        return jsonify({"error": "text_content is required"}), 400

    try:
        new_item = LatestUpdatesItem(
            text_content=str(text_content),
            redirect_url=str(redirect_url) if redirect_url else None,
        )
        modal.items.append(new_item)
        modal.updated_at = datetime.utcnow()
        modal.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_item.to_dict()), 201

# PUT /latestupdates/items/<item_id>
@latestupdates_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_item(item_id):
    modal = _ensure_modal_exists()
    item, idx = _find_item_by_id(modal, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    changed = False

    if "text_content" in data and data["text_content"] is not None:
        item.text_content = str(data["text_content"])
        changed = True
    if "redirect_url" in data:
        item.redirect_url = str(data["redirect_url"]) if data["redirect_url"] else None
        changed = True

    if changed:
        item.updated_at = datetime.utcnow()
        modal.items[idx] = item
        modal.updated_at = datetime.utcnow()
        modal.save()

    return jsonify(item.to_dict()), 200

# DELETE /latestupdates/items/<item_id>
@latestupdates_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    modal = _ensure_modal_exists()
    _, idx = _find_item_by_id(modal, item_id)
    if idx is None:
        return jsonify({"error": "Item not found"}), 404

    removed = modal.items.pop(idx)
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify({"deleted": str(removed.id)}), 200

# PUT /latestupdates/
@latestupdates_bp.route("/", methods=["PUT"])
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
        text_content = raw.get("text_content")
        redirect_url = raw.get("redirect_url", None)
        if not text_content:
            return jsonify({"error": f"items[{idx}] missing text_content"}), 400
        try:
            validated.append(
                LatestUpdatesItem(
                    text_content=str(text_content),
                    redirect_url=str(redirect_url) if redirect_url else None,
                )
            )
        except ValidationError as e:
            return jsonify({"error": "Validation failed", "details": str(e)}), 400

    modal.items = validated
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify(modal.to_dict()), 200

# POST /latestupdates/clear
@latestupdates_bp.route("/clear", methods=["POST"])
def clear_items():
    modal = _ensure_modal_exists()
    modal.items = []
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify({"status": "cleared", "items": []}), 200

# POST /latestupdates/ensure
@latestupdates_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    modal = _ensure_modal_exists()
    return jsonify({"modal_id": str(modal.id)}), 200
