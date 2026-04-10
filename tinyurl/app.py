# This standalone entry point is deprecated.
# TinyURL is now mounted as a blueprint in the portfolio app.
# Run the main app instead:  python ../app.py

from flask import Flask
from flasgger import Swagger
from models import init_db
from routes import tinyurl_bp

if __name__ == "__main__":
    app = Flask(__name__)
    app.config["SWAGGER"] = {"title": "TinyURL API", "uiversion": 3}
    Swagger(app)
    app.register_blueprint(tinyurl_bp)
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
