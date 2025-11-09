# routes/study_pdfs.py
from flask import Blueprint, jsonify, request
from mongoengine import (
    Document,
    StringField,
    URLField,
    DateTimeField,
    ValidationError,
)
from bson import ObjectId
from datetime import datetime

study_pdfs_bp = Blueprint("study_pdfs", __name__)

# Allowed courses (copied from your provided mapping keys)
ALLOWED_COURSES = [
    "UPSC",
    "KAS",
    "PDO",
    "VAO",
    "Group B",
    "CTI",
    "Grade 1 Secretary",
    "PCI",
    "AC SAAD",
    "PC",
]

ALLOWED_LANGUAGES = ["English", "Kannada"]

# --- StudyPDFItem as top-level Document (one document per PDF) ---
class StudyPDFItem(Document):
    meta = {"collection": "study_pdfs_items"}
    language = StringField(required=True, choices=ALLOWED_LANGUAGES)
    course = StringField(required=True, choices=ALLOWED_COURSES)
    topic = StringField(required=True)            # topic (subject/topic within the course)
    pdf_url = URLField(required=True)             # link to the PDF
    title = StringField(required=False)           # optional display title
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "language": self.language,
            "course": self.course,
            "topic": self.topic,
            "pdf_url": self.pdf_url,
            "title": self.title,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

# --- Helpers to synthesize the "modal" response expected by the frontend ---
def _all_items():
    # default order by created_at ascending for stable listing
    return list(StudyPDFItem.objects().order_by("created_at"))

def _find_item_by_id(item_id):
    try:
        oid = ObjectId(item_id)
    except Exception:
        oid = item_id
    try:
        return StudyPDFItem.objects.get(id=oid)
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
    modal_id = "study_pdfs_collection"
    return {
        "id": str(modal_id),
        "items": [i.to_dict() for i in items],
        "created_at": created_at.isoformat() if created_at else None,
        "updated_at": updated_at.isoformat() if updated_at else None,
    }

# --- Routes ---

# GET /study-pdfs/ -> return whole modal
@study_pdfs_bp.route("/", methods=["GET"])
def get_modal():
    return jsonify(_build_modal_dict()), 200

# GET /study-pdfs/items -> list items, supports optional query filters:
# ?language=English&course=UPSC&topic=Economy
@study_pdfs_bp.route("/items", methods=["GET"])
def list_items():
    qs = request.args
    language = qs.get("language")
    course = qs.get("course")
    topic = qs.get("topic")

    # Build a simple query using mongoengine if possible, otherwise filter in memory.
    # We'll try to use query filters for efficiency.
    query = {}
    if language:
        query["language"] = language
    if course:
        query["course"] = course
    if topic:
        # exact match case-insensitive: use regex if supported by your DB/driver
        # fallback to exact match
        from mongoengine.queryset.visitor import Q
        items_qs = StudyPDFItem.objects(**query).filter(Q(topic__iexact=topic))
        items = list(items_qs.order_by("created_at"))
    else:
        items = list(StudyPDFItem.objects(**query).order_by("created_at"))

    return jsonify({"items": [i.to_dict() for i in items]}), 200

# GET /study-pdfs/items/<item_id> -> single item
@study_pdfs_bp.route("/items/<item_id>", methods=["GET"])
def get_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item.to_dict()), 200

# POST /study-pdfs/items -> create new PDF entry
# body: { language, course, topic, pdf_url, title (optional) }
@study_pdfs_bp.route("/items", methods=["POST"])
def create_item():
    data = request.get_json(force=True, silent=True) or {}

    language = data.get("language")
    course = data.get("course")
    topic = data.get("topic")
    pdf_url = data.get("pdf_url")
    title = data.get("title")

    missing = [k for k, v in {
        "language": language,
        "course": course,
        "topic": topic,
        "pdf_url": pdf_url,
    }.items() if not v]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    if language not in ALLOWED_LANGUAGES:
        return jsonify({"error": f"language must be one of {ALLOWED_LANGUAGES}"}), 400
    if course not in ALLOWED_COURSES:
        return jsonify({"error": f"course must be one of {ALLOWED_COURSES}"}), 400

    try:
        new_item = StudyPDFItem(
            language=str(language),
            course=str(course),
            topic=str(topic),
            pdf_url=str(pdf_url),
            title=str(title) if title else None,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        new_item.save()
    except ValidationError as e:
        return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(new_item.to_dict()), 201

# PUT/PATCH /study-pdfs/items/<item_id> -> update (partial allowed)
@study_pdfs_bp.route("/items/<item_id>", methods=["PUT", "PATCH"])
def update_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    data = request.get_json(force=True, silent=True) or {}
    changed = False

    if "language" in data and data["language"] is not None:
        if data["language"] not in ALLOWED_LANGUAGES:
            return jsonify({"error": f"language must be one of {ALLOWED_LANGUAGES}"}), 400
        item.language = str(data["language"])
        changed = True
    if "course" in data and data["course"] is not None:
        if data["course"] not in ALLOWED_COURSES:
            return jsonify({"error": f"course must be one of {ALLOWED_COURSES}"}), 400
        item.course = str(data["course"])
        changed = True
    if "topic" in data and data["topic"] is not None:
        item.topic = str(data["topic"])
        changed = True
    if "pdf_url" in data and data["pdf_url"] is not None:
        item.pdf_url = str(data["pdf_url"])
        changed = True
    if "title" in data:
        item.title = str(data["title"]) if data["title"] else None
        changed = True

    if changed:
        item.updated_at = datetime.utcnow()
        try:
            item.save()
        except ValidationError as e:
            return jsonify({"error": "Validation failed", "details": str(e)}), 400

    return jsonify(item.to_dict()), 200

# DELETE /study-pdfs/items/<item_id> -> delete an entry
@study_pdfs_bp.route("/items/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    item = _find_item_by_id(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404

    deleted_id = str(item.id)
    item.delete()
    return jsonify({"deleted": deleted_id}), 200

# PUT /study-pdfs/ -> replace entire items list (atomic)
# body: {"items": [ {language, course, topic, pdf_url, title?}, ... ]}
@study_pdfs_bp.route("/", methods=["PUT"])
def replace_items():
    data = request.get_json(force=True, silent=True) or {}
    new_items = data.get("items")

    if not isinstance(new_items, list):
        return jsonify({"error": "items must be a list"}), 400

    validated = []
    for idx, raw in enumerate(new_items):
        if not isinstance(raw, dict):
            return jsonify({"error": f"items[{idx}] must be an object"}), 400

        language = raw.get("language")
        course = raw.get("course")
        topic = raw.get("topic")
        pdf_url = raw.get("pdf_url")
        title = raw.get("title", None)

        missing = [k for k, v in {
            "language": language,
            "course": course,
            "topic": topic,
            "pdf_url": pdf_url,
        }.items() if not v]
        if missing:
            return jsonify({"error": f"items[{idx}] missing required fields: {', '.join(missing)}"}), 400

        if language not in ALLOWED_LANGUAGES:
            return jsonify({"error": f"items[{idx}].language must be one of {ALLOWED_LANGUAGES}"}), 400
        if course not in ALLOWED_COURSES:
            return jsonify({"error": f"items[{idx}].course must be one of {ALLOWED_COURSES}"}), 400

        try:
            validated.append(
                StudyPDFItem(
                    language=str(language),
                    course=str(course),
                    topic=str(topic),
                    pdf_url=str(pdf_url),
                    title=str(title) if title else None,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
            )
        except ValidationError as e:
            return jsonify({"error": f"items[{idx}] validation failed", "details": str(e)}), 400

    # Replace collection: delete all existing then insert validated ones
    StudyPDFItem.objects.delete()
    for si in validated:
        si.save()

    return jsonify(_build_modal_dict()), 200

# POST /study-pdfs/clear -> clear all items (frontend expects empty items array)
@study_pdfs_bp.route("/clear", methods=["POST"])
def clear_items():
    StudyPDFItem.objects.delete()
    return jsonify({"status": "cleared", "items": []}), 200

# POST /study-pdfs/ensure -> return a stable modal id string (frontend expects modal_id)
@study_pdfs_bp.route("/ensure", methods=["POST"])
def ensure_and_get():
    return jsonify({"modal_id": str("study_pdfs_collection")}), 200

# GET /study-pdfs/search?language=English&course=UPSC&topic=Economy&page=1&per_page=20
@study_pdfs_bp.route("/search", methods=["GET"])
def search_items():
    """
    Required query params:
      - language (must be in ALLOWED_LANGUAGES)
      - course   (must be in ALLOWED_COURSES)
      - topic    (exact match, case-insensitive)

    Optional query params for pagination:
      - page     (1-based, default 1)
      - per_page (default 20, max 100)
    """
    qs = request.args

    language = qs.get("language")
    course = qs.get("course")
    topic = qs.get("topic")

    missing = [k for k, v in {"language": language, "course": course, "topic": topic}.items() if not v]
    if missing:
        return jsonify({"error": f"Missing required query params: {', '.join(missing)}"}), 400

    if language not in ALLOWED_LANGUAGES:
        return jsonify({"error": f"language must be one of {ALLOWED_LANGUAGES}"}), 400
    if course not in ALLOWED_COURSES:
        return jsonify({"error": f"course must be one of {ALLOWED_COURSES}"}), 400

    page_raw = qs.get("page", "1")
    per_page_raw = qs.get("per_page", "20")
    try:
        page = max(int(page_raw), 1)
        per_page = min(max(int(per_page_raw), 1), 100)
    except Exception:
        return jsonify({"error": "Invalid pagination parameters; 'page' and 'per_page' must be integers"}), 400

    # case-insensitive exact match on topic using __iexact
    from mongoengine.queryset.visitor import Q
    items_qs = StudyPDFItem.objects(language=language, course=course).filter(Q(topic__iexact=topic)).order_by("created_at")
    filtered = list(items_qs)

    total = len(filtered)
    total_pages = (total + per_page - 1) // per_page if per_page else 0

    start = (page - 1) * per_page
    end = start + per_page
    paged = filtered[start:end]

    return jsonify({
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
        "items": [i.to_dict() for i in paged],
    }), 200
