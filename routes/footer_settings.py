from flask import Blueprint, request, jsonify
from mongoengine import Document, StringField, DateTimeField
from datetime import datetime

# Define blueprint
footer_bp = Blueprint("footer_settings", __name__)

# Define model
class FooterSettings(Document):
    meta = {"collection": "footer_settings"}
    facebook = StringField()
    instagram = StringField()
    telegram = StringField()
    youtube = StringField()
    updated_at = DateTimeField(default=datetime.utcnow)

# GET footer settings
@footer_bp.route("/footer-settings", methods=["GET"])
def get_footer_settings():
    settings = FooterSettings.objects.first()
    if not settings:
        return jsonify({
            "facebook": "",
            "instagram": "",
            "telegram": "",
            "youtube": ""
        })
    return jsonify({
        "facebook": settings.facebook,
        "instagram": settings.instagram,
        "telegram": settings.telegram,
        "youtube": settings.youtube
    })

# UPDATE footer settings
@footer_bp.route("/footer-settings", methods=["PUT"])
def update_footer_settings():
    data = request.json or {}
    settings = FooterSettings.objects.first()
    if not settings:
        settings = FooterSettings()

    # Only assign allowed fields
    settings.facebook = data.get("facebook", "")
    settings.instagram = data.get("instagram", "")
    settings.telegram = data.get("telegram", "")
    settings.youtube = data.get("youtube", "")
    settings.updated_at = datetime.utcnow()

    settings.save()
    return jsonify({"message": "Footer settings updated successfully!"}), 200
