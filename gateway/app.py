from flask import Flask, jsonify
from config import SECRET_KEY
from routes.auth import auth_bp
from routes.validate import validate_bp
from routes.crypto import crypto_bp

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY

app.register_blueprint(auth_bp)
app.register_blueprint(validate_bp)
app.register_blueprint(crypto_bp)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
