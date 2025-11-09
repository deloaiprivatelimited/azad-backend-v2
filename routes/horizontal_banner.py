# routes/horizontal_banner.py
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

horizontal_banner_bp = Blueprint("horizontal_banner", __name__)

# Embedded banner item stored inside the single HorizontalBannerModal document
class HorizontalBannerItem(EmbeddedDocument):
    id = ObjectIdField(required=True, default=ObjectId)
    name = StringField(required=True)
    image_url = URLField(required=True)
    redirect_url = URLField(required=False)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "name": self.name,
            "image_url": self.image_url,
            "redirect_url": self.redirect_url,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# Single document that always exists and contains list of banner items
class HorizontalBannerModal(Document):
    items = EmbeddedDocumentListField(HorizontalBannerItem)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {"collection": "horizontal_banner_modal"}

    def to_dict(self):
        return {
            "id": str(self.id),
            "items": [i.to_dict() for i in self.items],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# Helper: ensure single modal exists
def _ensure_modal_exists():
    modal = HorizontalBannerModal.objects().first()
    if not modal:
        modal = HorizontalBannerModal(items=[])
        modal.save()
    return modal

# Utility to find item by id inside modal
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

# GET /horizontal-banner/ -> entire modal document
@horizontal_banner_bp.route("/", methods=["GET"])
def get_modal():
    modal = _ensure_modal_exists()
    return jsonify(modal.to_dict()), 200

# GET /horizontal-banner/items -> list of banners
@horizontal_banner_bp.route("/items", methods=["GET"])
def list_items():
    modal = _ensure_modal_exists()
    items = [i.to_dict() for i in modal.items]
    return jsonify({"items": items}), 200

# GET /horizontal-banner/items/<item_id> -> single banner
@horizontal_banner_bp.route("/items/<item_id>", methods=["GET"])
def get_item(item_id):
    modal = _ensure_modal_exists()
    item, _ = _find_item_by_id(modal, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item.to_dict()), 200

# POST /horizontal-banner/items -> create new banner
# body: { name, image_url, redirect_url (optional) }
@horizontal_banner_bp.route("/items", methods=["POST"])
def create_item():
    modal = _ensure_modal_exists()
    data = request.get_json(force=True, silent=True) or {}

    name = data.get("name")
    image_url = data.get("image_url")
    redirect_url = data.get("redirect_url")

    if not name:
        return jsonify({"error": "name is required"}), 400
    if not image_url:
        return jsonify({"error": "image_url is required"}), 400

    try:
        new_item = HorizontalBannerItem(
            name=str(name),
            image_url=str(image_url),
            redirect_url=str(redirect_url) if redirect_url else None,
        )
        modal.items.append(new_item)
        modal.updated_at = datetime.utcnow()
        modal.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_item.to_dict()), 201

# PUT/PATCH /horizontal-banner/items/<item_id> -> update existing banner (partial allowed)
@horizontal_banner_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_item(item_id):
    modal = _ensure_modal_exists()
    item, idx = _find_item_by_id(modal, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    changed = False

    if "name" in data and data["name"] is not None:
        item.name = str(data["name"])
        changed = True
    if "image_url" in data and data["image_url"] is not None:
        # image_url required for a banner; allow update only if provided non-empty
        item.image_url = str(data["image_url"])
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

# DELETE /horizontal-banner/items/<item_id> -> delete a banner
@horizontal_banner_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    modal = _ensure_modal_exists()
    _, idx = _find_item_by_id(modal, item_id)
    if idx is None:
        return jsonify({"error": "Item not found"}), 404

    removed = modal.items.pop(idx)
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify({"deleted": str(removed.id)}), 200

# PUT /horizontal-banner/ -> replace entire items list (atomic)
# body: {"items": [ {name, image_url, redirect_url}, ... ]}
@horizontal_banner_bp.route("/", methods=["PUT"])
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
        name = raw.get("name")
        image_url = raw.get("image_url")
        redirect_url = raw.get("redirect_url", None)
        if not name:
            return jsonify({"error": f"items[{idx}] missing name"}), 400
        if not image_url:
            return jsonify({"error": f"items[{idx}] missing image_url"}), 400
        try:
            validated.append(
                HorizontalBannerItem(
                    name=str(name),
                    image_url=str(image_url),
                    redirect_url=str(redirect_url) if redirect_url else None,
                )
            )
        except ValidationError as e:
            return jsonify({"error": "Validation failed", "details": str(e)}), 400

    modal.items = validated
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify(modal.to_dict()), 200

# POST /horizontal-banner/clear -> clear all banners but keep the modal document
@horizontal_banner_bp.route("/clear", methods=["POST"])
def clear_items():
    modal = _ensure_modal_exists()
    modal.items = []
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify({"status": "cleared", "items": []}), 200

# POST /horizontal-banner/ensure -> ensure modal exists and return its id
@horizontal_banner_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    modal = _ensure_modal_exists()
    return jsonify({"modal_id": str(modal.id)}), 200
