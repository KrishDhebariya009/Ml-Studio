from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    pass_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'created_at': self.created_at.isoformat()
        }

class TokenBlocklist(db.Model):
    __tablename__ = 'token_blocklist'
    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(36), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Dataset(db.Model):
    __tablename__ = 'datasets'
    id          = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name        = db.Column(db.String(255), nullable=False)
    file_path   = db.Column(db.String(500), nullable=False)
    file_hash   = db.Column(db.String(64), nullable=False)   # SHA-256 hex digest
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id     = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    user        = db.relationship('User', backref=db.backref('datasets', lazy=True))

    def to_dict(self):
        return {
            'id':          self.id,
            'name':        self.name,
            'file_path':   self.file_path,
            'file_hash':   self.file_hash,
            'uploaded_at': self.uploaded_at.isoformat(),
            'user_id':     self.user_id,
        }
