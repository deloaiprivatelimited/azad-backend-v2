# routes/book.py
from flask import Blueprint, jsonify, request
from mongoengine import (
    Document,
    StringField,
    URLField,
    FloatField,
    DateTimeField,
    ValidationError,
)
from bson import ObjectId
from datetime import datetime

book_bp = Blueprint("books", __name__)

# --- BookItem Model ---
class BookItem(Document):
    meta = {"collection": "book_items"}
    thumbnail_url = URLField(required=True)
    book_name = StringField(required=True)
    author = StringField(required=True)
    price = FloatField(required=True, min_value=0.0)
    description = StringField(required=False)
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "thumbnail_url": self.thumbnail_url,
            "book_name": self.book_name,
            "author": self.author,
            "price": self.price,
            "description": self.description,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# --- Helpers ---
def _all_books():
    return list(BookItem.objects().order_by("created_at"))


def _find_book_by_id(item_id):
    try:
        oid = ObjectId(item_id)
    except Exception:
        oid = item_id
    try:
        return BookItem.objects.get(id=oid)
    except Exception:
        return None


# --- Routes ---

# GET /books/items -> list all books
@book_bp.route("/items", methods=["GET"])
def list_books():
    items = _all_books()
    return jsonify({"items": [i.to_dict() for i in items]}), 200


# GET /books/items/<id> -> single book
@book_bp.route("/items/<item_id>", methods=["GET"])
def get_book(item_id):
    item = _find_book_by_id(item_id)
    if not item:
        return jsonify({"error": "Book not found"}), 404
    return jsonify(item.to_dict()), 200


# POST /books/items -> create new book
@book_bp.route("/items", methods=["POST"])
def create_book():
    data = request.get_json(force=True, silent=True) or {}

    required_fields = ["thumbnail_url", "book_name", "author", "price"]
    missing = [field for field in required_fields if not data.get(field)]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    try:
        price_val = float(data["price"])
        if price_val < 0:
            raise ValueError("Price must be >= 0")
    except Exception as e:
        return jsonify({"error": "Invalid price", "details": str(e)}), 400

    try:
        new_book = BookItem(
            thumbnail_url=str(data["thumbnail_url"]),
            book_name=str(data["book_name"]),
            author=str(data["author"]),
            price=price_val,
            description=str(data.get("description", "")) if data.get("description") else None,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        new_book.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_book.to_dict()), 201


# PUT/PATCH /books/items/<id> -> update book
@book_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_book(item_id):
    item = _find_book_by_id(item_id)
    if not item:
        return jsonify({"error": "Book not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    updated = False

    if "thumbnail_url" in data:
        item.thumbnail_url = data["thumbnail_url"]
        updated = True
    if "book_name" in data:
        item.book_name = data["book_name"]
        updated = True
    if "author" in data:
        item.author = data["author"]
        updated = True
    if "description" in data:
        item.description = data["description"]
        updated = True
    if "price" in data:
        try:
            item.price = float(data["price"])
            updated = True
        except:
            return jsonify({"error": "Invalid price"}), 400

    if updated:
        item.updated_at = datetime.utcnow()
        item.save()

    return jsonify(item.to_dict()), 200


# DELETE /books/items/<id>
@book_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_book(item_id):
    item = _find_book_by_id(item_id)
    if not item:
        return jsonify({"error": "Book not found"}), 404

    deleted_id = str(item.id)
    item.delete()
    return jsonify({"deleted": deleted_id}), 200
