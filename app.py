from flask import Flask, render_template, redirect, jsonify, request, Response
from functools import wraps
from flasgger import Swagger
import os

from tinyurl.models import init_db, get_url, get_db
from tinyurl.cache import url_cache
from tinyurl.routes import tinyurl_bp
from chashing.routes import chashing_bp
from ratelimiter.routes import ratelimiter_bp
from ratelimiter.middleware import init_rate_limiter
from taskqueue.routes import taskqueue_bp
from chat.routes import chat_bp
from caching.routes import caching_bp
from loadbalancer.routes import lb_bp
from notifications.routes import notif_bp
from wellarchitected.routes import wa_bp
from simulator.routes import simulator_bp


def create_app():
    app = Flask(__name__)

    # --- Basic Auth ---
    AUTH_USER = os.environ.get("AUTH_USER", "sysdesign")
    AUTH_PASS = os.environ.get("AUTH_PASS", "sysdesign")

    def check_auth(username, password):
        return username == AUTH_USER and password == AUTH_PASS

    @app.before_request
    def _require_auth():
        # SSE streams can't send auth headers, so exempt them
        if request.path.startswith("/notifications/api/stream/"):
            return None
        auth = request.authorization
        if not auth or not check_auth(auth.username, auth.password):
            return Response(
                "Login required", 401,
                {"WWW-Authenticate": 'Basic realm="System Design Portfolio"'}
            )

    # --- Portfolio landing page ---
    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/tinyurl/explain")
    def tinyurl_explain():
        return render_template("tinyurl_explain.html")

    @app.route("/tinyurl/app")
    def tinyurl_app():
        return render_template("tinyurl_app.html")

    @app.route("/chashing/explain")
    def chashing_explain():
        return render_template("chashing_explain.html")

    @app.route("/chashing/app")
    def chashing_app():
        return render_template("chashing_app.html")

    @app.route("/ratelimiter/explain")
    def ratelimiter_explain():
        return render_template("ratelimiter_explain.html")

    @app.route("/ratelimiter/app")
    def ratelimiter_app():
        return render_template("ratelimiter_app.html")

    @app.route("/taskqueue/explain")
    def taskqueue_explain():
        return render_template("taskqueue_explain.html")

    @app.route("/taskqueue/app")
    def taskqueue_app():
        return render_template("taskqueue_app.html")

    @app.route("/chat/explain")
    def chat_explain():
        return render_template("chat_explain.html")

    @app.route("/chat/app")
    def chat_app():
        return render_template("chat_app.html")

    @app.route("/caching/explain")
    def caching_explain():
        return render_template("caching_explain.html")

    @app.route("/caching/app")
    def caching_app():
        return render_template("caching_app.html")

    @app.route("/loadbalancer/explain")
    def lb_explain():
        return render_template("lb_explain.html")

    @app.route("/loadbalancer/app")
    def lb_app():
        return render_template("lb_app.html")

    @app.route("/notifications/explain")
    def notif_explain():
        return render_template("notif_explain.html")

    @app.route("/notifications/app")
    def notif_app():
        return render_template("notif_app.html")

    @app.route("/wellarchitected/explain")
    def wa_explain():
        return render_template("wellarchitected_explain.html")

    @app.route("/wellarchitected/app")
    def wa_app():
        return render_template("wellarchitected_app.html")

    @app.route("/patterns/quiz")
    def patterns_quiz():
        return render_template("patterns_quiz.html")

    @app.route("/patterns/flashcards")
    def patterns_flashcards():
        return render_template("patterns_flashcards.html")

    @app.route("/simulator/explain")
    def simulator_explain():
        return render_template("simulator_explain.html")

    @app.route("/simulator/app")
    def simulator_app():
        return render_template("simulator_app.html")

    # --- Swagger (covers all blueprints) ---
    app.config["SWAGGER"] = {
        "title": "System Design Portfolio API",
        "uiversion": 3,
        "description": "APIs for system design project demos",
        "version": "1.0.0",
        "specs_route": "/apidocs/",
        "head_text": """
            <style>
                .swagger-ui .topbar { display: flex !important; align-items: center; }
                .back-link {
                    position: fixed; top: 12px; right: 24px; z-index: 9999;
                    background: #1e293b; color: #38bdf8; padding: 6px 16px;
                    border-radius: 6px; text-decoration: none; font-weight: 600;
                    font-size: 14px; border: 1px solid #334155;
                    font-family: -apple-system, sans-serif;
                }
                .back-link:hover { background: #334155; }
            </style>
            <a class="back-link" href="/">← Portfolio</a>
        """,
    }
    Swagger(app)

    # --- Short URL redirect (top-level for clean URLs) ---
    @app.route("/<short_code>")
    def short_redirect(short_code):
        if not short_code.isalnum() or len(short_code) > 16:
            return jsonify({"error": "Not found"}), 404

        cached = url_cache.get(short_code)
        if cached:
            conn = get_db()
            conn.execute("UPDATE urls SET clicks = clicks + 1 WHERE short_code = ?", (short_code,))
            conn.commit()
            conn.close()
            return redirect(cached, code=302)

        record = get_url(short_code)
        if record is None:
            return jsonify({"error": "Not found"}), 404

        url_cache.put(short_code, record["long_url"])
        return redirect(record["long_url"], code=302)

    # --- Register project blueprints ---
    app.register_blueprint(tinyurl_bp, url_prefix="/tinyurl")
    app.register_blueprint(chashing_bp, url_prefix="/chashing")
    app.register_blueprint(ratelimiter_bp, url_prefix="/ratelimiter")
    app.register_blueprint(taskqueue_bp, url_prefix="/taskqueue")
    app.register_blueprint(chat_bp, url_prefix="/chat")
    app.register_blueprint(caching_bp, url_prefix="/caching")
    app.register_blueprint(lb_bp, url_prefix="/loadbalancer")
    app.register_blueprint(notif_bp, url_prefix="/notifications")
    app.register_blueprint(wa_bp, url_prefix="/wellarchitected")
    app.register_blueprint(simulator_bp, url_prefix="/simulator")

    # --- Rate limiter middleware (applies globally) ---
    init_rate_limiter(app)

    # --- Init databases ---
    with app.app_context():
        init_db()

    return app


# Module-level app for gunicorn: gunicorn app:app
app = create_app()

if __name__ == "__main__":
    print("\n  Portfolio running at http://localhost:5000")
    print("  TinyURL mounted at       /tinyurl")
    print("  Consistent Hashing at    /chashing")
    print("  Rate Limiter at          /ratelimiter")
    print("  Task Queue at            /taskqueue")
    print("  Chat at                  /chat")
    print("  Caching at               /caching")
    print("  Load Balancer at         /loadbalancer")
    print("  Notifications at         /notifications")
    print("  Well-Architected at      /wellarchitected\n")
    app.run(host="0.0.0.0", port=5000, debug=True)
