# routes/ranking.py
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

ranking_bp = Blueprint("ranking", __name__)

class RankingItem(EmbeddedDocument):
    id = ObjectIdField(required=True, default=ObjectId)
    image_url = URLField(required=True)
    name = StringField(required=True)
    # changed to StringField from IntField
    rank = StringField(required=True)
    exam = StringField(required=True)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "image_url": self.image_url,
            "name": self.name,
            "rank": self.rank,
            "exam": self.exam,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

class RankingModal(Document):
    items = EmbeddedDocumentListField(RankingItem)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    meta = {"collection": "ranking_modal"}

    def to_dict(self):
        return {
            "id": str(self.id),
            "items": [i.to_dict() for i in self.items],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

def _ensure_modal_exists():
    modal = RankingModal.objects().first()
    if not modal:
        modal = RankingModal(items=[])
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

# GET /ranking/ -> whole modal
@ranking_bp.route("/", methods=["GET"])
def get_modal():
    modal = _ensure_modal_exists()
    return jsonify(modal.to_dict()), 200

# GET /ranking/items -> list
@ranking_bp.route("/items", methods=["GET"])
def list_items():
    modal = _ensure_modal_exists()
    items = [i.to_dict() for i in modal.items]
    return jsonify({"items": items}), 200

# GET /ranking/items/<item_id> -> single
@ranking_bp.route("/items/<item_id>", methods=["GET"])
def get_item(item_id):
    modal = _ensure_modal_exists()
    item, _ = _find_item_by_id(modal, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item.to_dict()), 200

# POST /ranking/items -> create new ranking item
# body: { image_url, name, rank, exam }
@ranking_bp.route("/items", methods=["POST"])
def create_item():
    modal = _ensure_modal_exists()
    data = request.get_json(force=True, silent=True) or {}

    image_url = data.get("image_url")
    name = data.get("name")
    rank = data.get("rank")
    exam = data.get("exam")

    if not image_url:
        return jsonify({"error": "image_url is required"}), 400
    if not name:
        return jsonify({"error": "name is required"}), 400
    if rank is None:
        return jsonify({"error": "rank is required"}), 400
    if not exam:
        return jsonify({"error": "exam is required"}), 400

    # coerce rank to non-empty string
    try:
        rank_str = str(rank).strip()
        if not rank_str:
            raise ValueError("rank must be a non-empty string")
    except Exception as e:
        return jsonify({"error": "rank must be a non-empty string", "details": str(e)}), 400

    try:
        new_item = RankingItem(
            image_url=str(image_url),
            name=str(name),
            rank=rank_str,
            exam=str(exam),
        )
        modal.items.append(new_item)
        modal.updated_at = datetime.utcnow()
        modal.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_item.to_dict()), 201

# PUT/PATCH /ranking/items/<item_id> -> partial update allowed
@ranking_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_item(item_id):
    modal = _ensure_modal_exists()
    item, idx = _find_item_by_id(modal, item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    changed = False

    if "image_url" in data and data["image_url"] is not None:
        item.image_url = str(data["image_url"])
        changed = True
    if "name" in data and data["name"] is not None:
        item.name = str(data["name"])
        changed = True
    if "rank" in data and data["rank"] is not None:
        try:
            rank_str = str(data["rank"]).strip()
            if not rank_str:
                raise ValueError("rank must be a non-empty string")
            item.rank = rank_str
            changed = True
        except Exception as e:
            return jsonify({"error": "rank must be a non-empty string", "details": str(e)}), 400
    if "exam" in data and data["exam"] is not None:
        item.exam = str(data["exam"])
        changed = True

    if changed:
        item.updated_at = datetime.utcnow()
        modal.items[idx] = item
        modal.updated_at = datetime.utcnow()
        modal.save()

    return jsonify(item.to_dict()), 200

# DELETE /ranking/items/<item_id> -> delete
@ranking_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    modal = _ensure_modal_exists()
    _, idx = _find_item_by_id(modal, item_id)
    if idx is None:
        return jsonify({"error": "Item not found"}), 404

    removed = modal.items.pop(idx)
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify({"deleted": str(removed.id)}), 200

# PUT /ranking/ -> replace entire items list (atomic)
# body: {"items": [ {image_url, name, rank, exam}, ... ]}
@ranking_bp.route("/", methods=["PUT"])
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
        image_url = raw.get("image_url")
        name = raw.get("name")
        rank = raw.get("rank")
        exam = raw.get("exam")

        if not image_url:
            return jsonify({"error": f"items[{idx}] missing image_url"}), 400
        if not name:
            return jsonify({"error": f"items[{idx}] missing name"}), 400
        if rank is None:
            return jsonify({"error": f"items[{idx}] missing rank"}), 400
        if not exam:
            return jsonify({"error": f"items[{idx}] missing exam"}), 400

        try:
            rank_str = str(rank).strip()
            if not rank_str:
                raise ValueError("rank must be a non-empty string")
        except Exception as e:
            return jsonify({"error": f"items[{idx}].rank must be a non-empty string", "details": str(e)}), 400

        try:
            validated.append(
                RankingItem(
                    image_url=str(image_url),
                    name=str(name),
                    rank=rank_str,
                    exam=str(exam),
                )
            )
        except ValidationError as e:
            return jsonify({"error": "Validation failed", "details": str(e)}), 400

    modal.items = validated
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify(modal.to_dict()), 200

# POST /ranking/clear -> clear all but keep modal document
@ranking_bp.route("/clear", methods=["POST"])
def clear_items():
    modal = _ensure_modal_exists()
    modal.items = []
    modal.updated_at = datetime.utcnow()
    modal.save()
    return jsonify({"status": "cleared", "items": []}), 200

# POST /ranking/ensure -> ensure modal exists and return its id
@ranking_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    modal = _ensure_modal_exists()
    return jsonify({"modal_id": str(modal.id)}), 200
