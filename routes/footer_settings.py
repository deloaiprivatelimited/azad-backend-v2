from flask import Blueprint, request, jsonify
from mongoengine import Document, StringField
from datetime import datetime

footer_bp = Blueprint("footer_settings", __name__)

class FooterSettings(Document):
    meta = {"collection": "footer_settings"}

    facebook = StringField()
    instagram = StringField()
    twitter = StringField()
    linkedin = StringField()
    youtube = StringField()
    updated_at = StringField(default=lambda: datetime.utcnow().isoformat())


# GET FOOTER SETTINGS
@footer_bp.route("/footer-settings", methods=["GET"])
def get_footer_settings():
    settings = FooterSettings.objects.first()

    if not settings:
        return jsonify({
            "facebook": "",
            "instagram": "",
            "twitter": "",
            "linkedin": "",
            "youtube": "",
        })

    return jsonify({
        "facebook": settings.facebook,
        "instagram": settings.instagram,
        "twitter": settings.twitter,
        "linkedin": settings.linkedin,
        "youtube": settings.youtube,
    })


# UPDATE FOOTER SETTINGS
@footer_bp.route("/footer-settings", methods=["PUT"])
def update_footer_settings():
    data = request.json or {}

    settings = FooterSettings.objects.first()
    if not settings:
        settings = FooterSettings()

    settings.facebook = data.get("facebook", "")
    settings.instagram = data.get("instagram", "")
    settings.twitter = data.get("twitter", "")
    settings.linkedin = data.get("linkedin", "")
    settings.youtube = data.get("youtube", "")
    settings.updated_at = datetime.utcnow().isoformat()

    settings.save()

    return jsonify({"message": "Footer settings updated successfully!"}), 200
