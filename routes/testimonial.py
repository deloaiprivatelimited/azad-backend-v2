from flask import Blueprint, jsonify, request
from mongoengine import (
    Document,
    StringField,
    IntField,
    DateTimeField,
)
from bson import ObjectId
from datetime import datetime

testimonial_bp = Blueprint("testimonials", __name__)

# --------------------------
#   MODEL
# --------------------------
class Testimonial(Document):
    meta = {"collection": "testimonials"}

    image = StringField(required=True)
    name = StringField(required=True)
    role = StringField(required=True)
    message = StringField(required=True)
    rating = IntField(required=True, min_value=1, max_value=5)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "image": self.image,
            "name": self.name,
            "role": self.role,
            "message": self.message,
            "rating": self.rating,
            "created_at": self._fmt(self.created_at),
            "updated_at": self._fmt(self.updated_at),
        }

    def _fmt(self, dt):
        if not dt:
            return None

        # If it's already a string stored in DB
        if isinstance(dt, str):
            return dt
        
        # Proper datetime
        return dt.isoformat()



# --------------------------
#   HELPERS
# --------------------------
def _find_testimonial(item_id):
    try:
        oid = ObjectId(item_id)
    except:
        oid = item_id

    try:
        return Testimonial.objects.get(id=oid)
    except:
        return None


# --------------------------
#   ROUTES
# --------------------------

# List all
@testimonial_bp.route("", methods=["GET"])
def list_testimonials():
    items = Testimonial.objects().order_by("-created_at")
    return jsonify({"testimonials": [i.to_dict() for i in items]}), 200


# Create
@testimonial_bp.route("", methods=["POST"])
def create_testimonial():
    data = request.get_json()

    if not data:
        return jsonify({"error": "Invalid or missing JSON"}), 400

    required = ["image", "name", "role", "message", "rating"]
    missing = [f for f in required if f not in data or data[f] == ""]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    try:
        rating = int(data["rating"])
        if rating < 1 or rating > 5:
            return jsonify({"error": "Rating must be between 1 and 5"}), 400

        new_item = Testimonial(
            image=data["image"],
            name=data["name"],
            role=data["role"],
            message=data["message"],
            rating=rating,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        new_item.save()

        return jsonify(new_item.to_dict()), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 400


# Update
@testimonial_bp.route("/<item_id>", methods=["PUT", "PATCH"])
def update_testimonial(item_id):
    item = _find_testimonial(item_id)
    if not item:
        return jsonify({"error": "Not found"}), 404

    data = request.get_json()
    if not data:
        return jsonify({"error": "Invalid JSON"}), 400

    # Update only provided fields
    if "image" in data: item.image = data["image"]
    if "name" in data: item.name = data["name"]
    if "role" in data: item.role = data["role"]
    if "message" in data: item.message = data["message"]

    if "rating" in data:
        try:
            rating = int(data["rating"])
            if rating < 1 or rating > 5:
                return jsonify({"error": "Rating must be 1–5"}), 400
            item.rating = rating
        except:
            return jsonify({"error": "Invalid rating"}), 400

    item.updated_at = datetime.utcnow()
    item.save()

    return jsonify(item.to_dict()), 200


# Delete
@testimonial_bp.route("/<item_id>", methods=["DELETE"])
def delete_testimonial(item_id):
    item = _find_testimonial(item_id)
    if not item:
        return jsonify({"error": "Not found"}), 404

    item.delete()
    return jsonify({"deleted": item_id}), 200
