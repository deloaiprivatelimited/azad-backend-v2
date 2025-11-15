# routes/gallery_single.py
from flask import Blueprint, jsonify, request
from mongoengine import Document, ListField, URLField
from datetime import datetime

gallery_single_bp = Blueprint("gallery_single", __name__)

class SingleImageGallery(Document):
    meta = {"collection": "single_gallery"}
    gallery_id = "gallery_images"       # always same ID
    images = ListField(URLField(), required=True)
    updated_at = datetime.utcnow()

    def to_dict(self):
        return {
            "id": self.gallery_id,
            "images": list(self.images),
            "updated_at": self.updated_at.isoformat()
        }

# --- Helpers ---
def _get_gallery():
    doc = SingleImageGallery.objects.first()
    if doc:
        return doc
    # create empty doc if missing
    doc = SingleImageGallery(id=SingleImageGallery.gallery_id, images=[])
    doc.save()
    return doc

# --- Routes ---

# GET gallery
@gallery_single_bp.route("/", methods=["GET"])
def get_gallery():
    g = _get_gallery()
    return jsonify(g.to_dict()), 200

# PUT replace all images
# body: { "images": ["url1","url2", ...] }
@gallery_single_bp.route("/", methods=["PUT"])
def replace_all():
    data = request.get_json(force=True, silent=True) or {}
    images = data.get("images")

    if not isinstance(images, list):
        return jsonify({"error": "images must be a list"}), 400

    g = _get_gallery()
    g.images = [str(x) for x in images]
    g.updated_at = datetime.utcnow()
    g.save()

    return jsonify(g.to_dict()), 200

# POST add images
# body: { "images": ["url1","url2"] }
@gallery_single_bp.route("/add", methods=["POST"])
def add_images():
    data = request.get_json(force=True, silent=True) or {}
    images = data.get("images")

    if not isinstance(images, list):
        return jsonify({"error": "images must be a list"}), 400

    g = _get_gallery()
    for u in images:
        g.images.append(str(u))
    g.updated_at = datetime.utcnow()
    g.save()

    return jsonify(g.to_dict()), 200

# DELETE single image by index
@gallery_single_bp.route("/images/<int:index>", methods=["DELETE"])
def delete_image(index):
    g = _get_gallery()
    if index < 0 or index >= len(g.images):
        return jsonify({"error": "Invalid index"}), 400

    removed = g.images.pop(index)
    g.updated_at = datetime.utcnow()
    g.save()

    return jsonify({
        "deleted": removed,
        "gallery": g.to_dict()
    }), 200

# DELETE all images
@gallery_single_bp.route("/clear", methods=["POST"])
def clear_gallery():
    g = _get_gallery()
    g.images = []
    g.updated_at = datetime.utcnow()
    g.save()
    return jsonify(g.to_dict()), 200
