# routes/gallery_single.py
from flask import Blueprint, jsonify, request
from mongoengine import Document, StringField, ListField, URLField, DateTimeField
from datetime import datetime

gallery_single_bp = Blueprint("gallery_single", __name__)

class SingleImageGallery(Document):
    meta = {"collection": "single_gallery"}
    # use a string primary key so we can force a single document with id "gallery_images"
    id = StringField(primary_key=True, default="gallery_images")
    images = ListField(URLField(), default=list)            # default empty list (valid)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "images": list(self.images),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# --- Helpers ---
def _get_gallery():
    doc = SingleImageGallery.objects.first()
    if doc:
        return doc
    # create empty doc with the string id (no ObjectId required)
    doc = SingleImageGallery(id="gallery_images", images=[])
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
    if not isinstance(images, list) or not images:
        return jsonify({"error": "images must be a non-empty list"}), 400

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
    return jsonify({"deleted": removed, "gallery": g.to_dict()}), 200

# DELETE all images (clear)
@gallery_single_bp.route("/clear", methods=["POST"])
def clear_gallery():
    g = _get_gallery()
    g.images = []
    g.updated_at = datetime.utcnow()
    g.save()
    return jsonify(g.to_dict()), 200

# Ensure and return modal id
@gallery_single_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    _get_gallery()
    return jsonify({"modal_id": "gallery_images"}), 200
