from flask import Flask, jsonify
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from datetime import timedelta
import os

from models.database import db, TokenBlocklist
from authorization import auth_bp, bcrypt
from datasets import datasets_bp
from preprocess import preprocess_bp
from experiments import experiments_bp
from explain import explain_bp

def create_app():
    app = Flask(__name__)

    # Configuration
    basedir = os.path.abspath(os.path.dirname(__name__))
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DATABASE_URL',
        'sqlite:///' + os.path.join(basedir, 'ml_studio.db')
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # Security Keys
    app.config['SECRET_KEY'] = 'super-secret-key-change-in-production'
    app.config['JWT_SECRET_KEY'] = 'super-jwt-secret-key-change-in-production'
    
    # Token expiration times
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=1)

    # File upload limit (50 MB)
    app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

    # Initialize extensions
    db.init_app(app)
    bcrypt.init_app(app)
    jwt = JWTManager(app)
    CORS(app, origins=["http://localhost:5173", "http://127.0.0.1:5173"],
         supports_credentials=True)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(datasets_bp)
    app.register_blueprint(preprocess_bp)
    app.register_blueprint(experiments_bp)
    app.register_blueprint(explain_bp)

    # Set up JWT blocklist loader
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload: dict) -> bool:
        jti = jwt_payload["jti"]
        token = db.session.query(TokenBlocklist.id).filter_by(jti=jti).scalar()
        return token is not None

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        return jsonify(
            {"msg": "The token has been revoked", "error": "token_revoked"}
        ), 401

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify(
            {"msg": "The token has expired", "error": "token_expired"}
        ), 401
    
    @jwt.invalid_token_loader
    def invalid_token_callback(error_string):
        return jsonify(
            {"msg": f"Token is invalid: {error_string}", "error": "invalid_token"}
        ), 401

    @jwt.unauthorized_loader
    def missing_token_callback(error):
        return jsonify(
            {"msg": "Request does not contain an access token", "error": "authorization_required"}
        ), 401


    # Create tables + run lightweight column migrations
    with app.app_context():
        db.create_all()
        # Add feature_importance_json column if it doesn't exist yet
        # (db.create_all won't alter existing tables)
        try:
            db.session.execute(db.text(
                "ALTER TABLE experiment_results "
                "ADD COLUMN IF NOT EXISTS feature_importance_json TEXT"
            ))
            db.session.commit()
        except Exception:
            db.session.rollback()

    @app.route('/')
    def index():
        return jsonify({"msg": "Welcome to ML Studio API"}), 200

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)
