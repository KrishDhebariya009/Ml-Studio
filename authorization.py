from flask import Blueprint, request, jsonify
from flask_bcrypt import Bcrypt
from flask_jwt_extended import (
    create_access_token, jwt_required, get_jwt_identity, get_jwt
)
from models.database import db, User, TokenBlocklist
import re

auth_bp = Blueprint('auth_bp', __name__)
bcrypt = Bcrypt()

def is_valid_email(email):
    """Basic email validation regex."""
    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return re.match(pattern, email) is not None

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()

    if not data:
        return jsonify({"msg": "Missing JSON in request"}), 400

    name = data.get('name')
    email = data.get('email')
    password = data.get('password')

    if not name or not email or not password:
        return jsonify({"msg": "Missing required fields: name, email, password"}), 400

    if not is_valid_email(email):
        return jsonify({"msg": "Invalid email format"}), 400

    # Check if user already exists
    if User.query.filter_by(email=email).first():
        return jsonify({"msg": "Email already registered"}), 409

    # Hash the password
    pass_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    # Create new user
    new_user = User(
        name=name,
        email=email,
        pass_hash=pass_hash
    )

    try:
        db.session.add(new_user)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": "Error saving user to database", "error": str(e)}), 500

    # Generate access token so user doesn't have to login immediately
    access_token = create_access_token(identity=str(new_user.id))

    return jsonify({
        "msg": "User registered successfully",
        "access_token": access_token,
        "user": new_user.to_dict()
    }), 201


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()

    if not data:
        return jsonify({"msg": "Missing JSON in request"}), 400

    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return jsonify({"msg": "Missing required fields: email, password"}), 400

    user = User.query.filter_by(email=email).first()

    if not user or not bcrypt.check_password_hash(user.pass_hash, password):
        return jsonify({"msg": "Invalid email or password"}), 401

    access_token = create_access_token(identity=str(user.id))
    return jsonify({
        "msg": "Logged in successfully",
        "access_token": access_token,
        "user": user.to_dict()
    }), 200


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    current_user_id = get_jwt_identity()
    user = db.session.get(User, current_user_id)
    
    if not user:
        return jsonify({"msg": "User not found"}), 404

    return jsonify({
        "user": user.to_dict()
    }), 200


@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    jti = get_jwt()["jti"]
    
    try:
        db.session.add(TokenBlocklist(jti=jti))
        db.session.commit()
        return jsonify({"msg": "Successfully logged out"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": "Failed to log out", "error": str(e)}), 500
