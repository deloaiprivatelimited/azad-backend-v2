from flask import Flask
from mongoengine import connect
from routes.login import auth_bp
from routes.s3_preassign import s3_presign_bp
from routes.latestupdates import latestupdates_bp
from flask_cors import CORS
from routes.footer_settings import footer_bp
from routes.book import book_bp




from dotenv import load_dotenv

load_dotenv()  # Load environment variables from .env

app = Flask(__name__)
app.config['SECRET_KEY'] = 'supersecretkey123'  # change in production
CORS(app)

# MongoDB Connection
app.config['MONGODB_SETTINGS'] = {
    'db': 'test_db',
    'host': 'mongodb+srv://user:user@cluster0.gc8nm.mongodb.net/'
}

try:
    connect(**app.config['MONGODB_SETTINGS'])
    print("✅ MongoDB connected successfully!")
except Exception as e:
    print(f"❌ MongoDB connection failed: {e}")
# in your main app file (where you had auth_bp and s3_presign_bp)
from routes.login import auth_bp
from routes.s3_preassign import s3_presign_bp

from routes.latestupdates import latestupdates_bp
from routes.footer_settings import footer_bp
from routes.book import book_bp
from routes.topscroll import topscroll_bp
from routes.horizontal_banner import horizontal_banner_bp
from routes.ranking import ranking_bp
from routes.faculty import faculty_bp
from routes.sidebanner import side_banner_bp
from routes.current_affairs import current_affairs_bp
from routes.dmq import dmq_bp
from routes.pyq import pyq_bp
from routes.course import course_bp
from routes.study_pdfs import study_pdfs_bp
from routes.testimonial import testimonial_bp
from routes.gallery import gallery_single_bp
# ---------------------------------------
#  Register Blueprints
# ---------------------------------------
app.register_blueprint(auth_bp, url_prefix="/auth")
app.register_blueprint(gallery_single_bp, url_prefix="/gallery")
app.register_blueprint(s3_presign_bp)

app.register_blueprint(latestupdates_bp, url_prefix="/latestupdates")
app.register_blueprint(footer_bp, url_prefix="/api/footer")

app.register_blueprint(book_bp, url_prefix="/books")
app.register_blueprint(course_bp, url_prefix="/course")
app.register_blueprint(pyq_bp, url_prefix="/pyq")
app.register_blueprint(dmq_bp, url_prefix="/dmq")
app.register_blueprint(study_pdfs_bp, url_prefix="/study-pdfs")

app.register_blueprint(testimonial_bp, url_prefix="/testimonials")

app.register_blueprint(topscroll_bp, url_prefix="/topscroll")
app.register_blueprint(horizontal_banner_bp, url_prefix="/horizontal-banner")
app.register_blueprint(side_banner_bp, url_prefix="/side-banner")

app.register_blueprint(ranking_bp, url_prefix="/ranking")
app.register_blueprint(faculty_bp, url_prefix="/faculty")
app.register_blueprint(current_affairs_bp, url_prefix="/current-affairs")

@app.route('/')
def home():
    return "Flask + MongoDB + JWT demo is running!"

if __name__ == '__main__':
    app.run(debug=True)
