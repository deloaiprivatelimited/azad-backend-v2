# routes/current_affairs.py
from flask import Blueprint, jsonify, request
from mongoengine import (
    Document,
    StringField,
    URLField,
    ListField,
    DateTimeField,
    ValidationError,
)
from bson import ObjectId
from datetime import datetime

current_affairs_bp = Blueprint("current_affairs", __name__)

# --- CurrentAffairItem as top-level Document (one document per affair) ---
class CurrentAffairItem(Document):
    meta = {"collection": "current_affairs_items"}
    title = StringField(required=True)
    content = StringField(required=True)
    images = ListField(URLField(), required=True)            # list of image URLs
    category = StringField(required=True)
    date = DateTimeField(required=True)                      # event/publication date
    tags = ListField(StringField(), default=[])              # list of tags/keywords
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "title": self.title,
            "content": self.content,
            "images": list(self.images) if self.images else [],
            "category": self.category,
            "date": self.date.isoformat() if self.date else None,
            "tags": list(self.tags) if self.tags else [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# --- Helpers to synthesize the "modal" response expected by the frontend ---
def _all_items():
    return list(CurrentAffairItem.objects().order_by("date"))

def _find_item_by_id(item_id):
    # accept ObjectId hex string or raw string; try to convert to ObjectId first
    try:
        oid = ObjectId(item_id)
    except Exception:
        oid = item_id
    try:
        item = CurrentAffairItem.objects.get(id=oid)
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

    modal_id = "current_affairs_collection"

    return {
        "id": str(modal_id),
        "items": [i.to_dict() for i in items],
        "created_at": created_at.isoformat() if created_at else None,
        "updated_at": updated_at.isoformat() if updated_at else None,
    }

def _parse_iso_datetime(value):
    """
    Try parsing an ISO 8601 datetime string. Raises ValueError on failure.
    """
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValueError("date must be an ISO8601 string or datetime")
    try:
        return datetime.fromisoformat(value)
    except Exception as e:
        from datetime import datetime as _dt
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return _dt.strptime(value, fmt)
            except Exception:
                continue
        raise ValueError(f"unable to parse date: {e}")

# --- Routes ---

# GET /current-affairs/ -> full modal
@current_affairs_bp.route("/", methods=["GET"])
def get_modal():
    return jsonify(_build_modal_dict()), 200

# GET /current-affairs/items -> list of items
@current_affairs_bp.route("/items", methods=["GET"])
def list_items():
    items = _all_items()
    return jsonify({"items": [i.to_dict() for i in items]}), 200

# GET /current-affairs/items/<item_id> -> single item
@current_affairs_bp.route("/items/<item_id>", methods=["GET"])
def get_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item.to_dict()), 200

# POST /current-affairs/items -> create new current affair
# body: { title, content, images: [url,...], category, date (ISO string), tags: [str,...] (optional) }
@current_affairs_bp.route("/items", methods=["POST"])
def create_item():
    data = request.get_json(force=True, silent=True) or {}

    title = data.get("title")
    content = data.get("content")
    images = data.get("images")
    category = data.get("category")
    date_raw = data.get("date")
    tags = data.get("tags", [])

    missing = [k for k, v in {
        "title": title,
        "content": content,
        "images": images,
        "category": category,
        "date": date_raw,
    }.items() if not v and v != 0]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    if not isinstance(images, list) or not images:
        return jsonify({"error": "images must be a non-empty list of image URLs"}), 400
    if not isinstance(tags, list):
        return jsonify({"error": "tags must be a list"}), 400

    try:
        date_val = _parse_iso_datetime(date_raw)
    except ValueError as e:
        return jsonify({"error": "Invalid date", "details": str(e)}), 400

    try:
        new_item = CurrentAffairItem(
            title=str(title),
            content=str(content),
            images=[str(x) for x in images],
            category=str(category),
            date=date_val,
            tags=[str(t) for t in tags],
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        new_item.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_item.to_dict()), 201

# PUT/PATCH /current-affairs/items/<item_id> -> update existing item (partial allowed)
@current_affairs_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    changed = False

    if "title" in data and data["title"] is not None:
        item.title = str(data["title"])
        changed = True
    if "content" in data and data["content"] is not None:
        item.content = str(data["content"])
        changed = True
    if "images" in data:
        images = data["images"]
        if not isinstance(images, list) or not images:
            return jsonify({"error": "images must be a non-empty list of image URLs"}), 400
        item.images = [str(x) for x in images]
        changed = True
    if "category" in data and data["category"] is not None:
        item.category = str(data["category"])
        changed = True
    if "date" in data and data["date"] is not None:
        try:
            item.date = _parse_iso_datetime(data["date"])
            changed = True
        except ValueError as e:
            return jsonify({"error": "Invalid date", "details": str(e)}), 400
    if "tags" in data:
        tags = data["tags"]
        if not isinstance(tags, list):
            return jsonify({"error": "tags must be a list"}), 400
        item.tags = [str(t) for t in tags]
        changed = True

    if changed:
        item.updated_at = datetime.utcnow()
        try:
            item.save()
        except ValidationError as e:
            return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(item.to_dict()), 200

# DELETE /current-affairs/items/<item_id> -> delete an item
@current_affairs_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    deleted_id = str(item.id)
    item.delete()
    return jsonify({"deleted": deleted_id}), 200

# PUT /current-affairs/ -> replace entire items list (atomic)
# body: {"items": [ {title, content, images, category, date, tags?}, ... ]}
@current_affairs_bp.route("/", methods=["PUT"])
def replace_items():
    data = request.get_json(force=True, silent=True) or {}
    new_items = data.get("items")

    if not isinstance(new_items, list):
        return jsonify({"error": "items must be a list"}), 400

    validated = []
    for idx, raw in enumerate(new_items):
        if not isinstance(raw, dict):
            return jsonify({"error": f"items[{idx}] must be an object"}), 400

        title = raw.get("title")
        content = raw.get("content")
        images = raw.get("images")
        category = raw.get("category")
        date_raw = raw.get("date")
        tags = raw.get("tags", [])

        missing = [k for k, v in {
            "title": title,
            "content": content,
            "images": images,
            "category": category,
            "date": date_raw,
        }.items() if not v and v != 0]
        if missing:
            return jsonify({"error": f"items[{idx}] missing required fields: {', '.join(missing)}"}), 400

        if not isinstance(images, list) or not images:
            return jsonify({"error": f"items[{idx}].images must be a non-empty list"}), 400
        if not isinstance(tags, list):
            return jsonify({"error": f"items[{idx}].tags must be a list"}), 400

        try:
            date_val = _parse_iso_datetime(date_raw)
        except ValueError as e:
            return jsonify({"error": f"items[{idx}].date invalid", "details": str(e)}), 400

        try:
            validated.append(
                CurrentAffairItem(
                    title=str(title),
                    content=str(content),
                    images=[str(x) for x in images],
                    category=str(category),
                    date=date_val,
                    tags=[str(t) for t in tags],
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
            )
        except ValidationError as e:
            return jsonify({"error": f"items[{idx}] validation failed", "details": str(e)}), 400

    # Replace collection: delete all existing then insert validated ones
    CurrentAffairItem.objects.delete()
    for ci in validated:
        ci.save()

    return jsonify(_build_modal_dict()), 200

# POST /current-affairs/clear -> clear all items but keep modal document (frontend expects empty items array)
@current_affairs_bp.route("/clear", methods=["POST"])
def clear_items():
    CurrentAffairItem.objects.delete()
    return jsonify({"status": "cleared", "items": []}), 200

# POST /current-affairs/ensure -> ensure modal exists and return its id
@current_affairs_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    return jsonify({"modal_id": str("current_affairs_collection")}), 200

@current_affairs_bp.route("/items/filter", methods=["GET"])
def filter_items():
    """
    Supported query params:
      - category=<string>          exact match (case-insensitive)
      - tag=<string>               match if tag is present in tags list
      - start=<ISO or YYYY-MM-DD>  start date inclusive
      - end=<ISO or YYYY-MM-DD>    end date inclusive
      - search=<string>            substring match in title/content
      - sort=<field>[:asc|:desc]   supports 'date', 'title', 'category' (default 'date:desc')
      - limit=<int>                number of results (default 50, max 500)
      - offset=<int>               skip results (default 0)
    """
    qs = request.args

    category = qs.get("category")
    tag = qs.get("tag")
    start_raw = qs.get("start")
    end_raw = qs.get("end")
    search = qs.get("search")
    sort_raw = qs.get("sort", "date:desc")
    limit_raw = qs.get("limit", "50")
    offset_raw = qs.get("offset", "0")

    # Parse dates
    start_dt = None
    end_dt = None
    try:
        if start_raw:
            start_dt = _parse_iso_datetime(start_raw)
        if end_raw:
            end_dt = _parse_iso_datetime(end_raw)
    except ValueError as e:
        return jsonify({"error": "Invalid date parameter", "details": str(e)}), 400

    # Parse pagination
    try:
        limit = min(max(int(limit_raw), 1), 500)
        offset = max(int(offset_raw), 0)
    except Exception:
        return jsonify({"error": "Invalid pagination parameters"}), 400

    # Parse sort
    try:
        parts = sort_raw.split(":")
        field = parts[0]
        direction = parts[1].lower() if len(parts) > 1 else "desc"
        if field not in ("date", "title", "category"):
            raise ValueError("unsupported sort field")
        if direction not in ("asc", "desc"):
            raise ValueError("unsupported sort direction")
        reverse = direction == "desc"
    except Exception as e:
        return jsonify({"error": "Invalid sort parameter", "details": str(e)}), 400

    # Load all items from DB and apply filtering in memory to preserve original semantics
    items = _all_items()

    def matches(it):
        if category and it.category.lower() != category.lower():
            return False
        if tag and (tag.lower() not in [t.lower() for t in it.tags]):
            return False
        if start_dt and it.date < start_dt:
            return False
        if end_dt and it.date > end_dt:
            return False
        if search:
            s = search.lower()
            if s not in (it.title or "").lower() and s not in (it.content or "").lower():
                return False
        return True

    filtered = [it for it in items if matches(it)]

    # Sorting
    if field == "date":
        filtered.sort(key=lambda x: x.date or datetime.min, reverse=reverse)
    elif field == "title":
        filtered.sort(key=lambda x: (x.title or "").lower(), reverse=reverse)
    elif field == "category":
        filtered.sort(key=lambda x: (x.category or "").lower(), reverse=reverse)

    # Pagination
    total = len(filtered)
    start = offset
    end = offset + limit
    paged = filtered[start:end]

    return jsonify({
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [i.to_dict() for i in paged],
    }), 200
