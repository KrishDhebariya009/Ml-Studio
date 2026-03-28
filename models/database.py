from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json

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


class PreprocessedDataset(db.Model):
    __tablename__ = 'preprocessed_datasets'
    id                = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id           = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    dataset_id        = db.Column(db.Integer, db.ForeignKey('datasets.id'), nullable=False)
    name              = db.Column(db.String(255), nullable=False)
    file_path         = db.Column(db.String(500), nullable=False)
    file_hash         = db.Column(db.String(64))
    pipeline_hash     = db.Column(db.String(64), index=True)   # SHA-256 of pipeline JSON — cache key
    pipeline_json     = db.Column(db.Text, nullable=False)      # stringified JSON array
    preprocessing_log = db.Column(db.Text)                      # stringified JSON summary
    rows_in           = db.Column(db.Integer)
    rows_out          = db.Column(db.Integer)
    cols_in           = db.Column(db.Integer)
    cols_out          = db.Column(db.Integer)
    created_at        = db.Column(db.DateTime, default=datetime.utcnow)

    user    = db.relationship('User', backref=db.backref('preprocessed_datasets', lazy=True))
    dataset = db.relationship('Dataset', backref=db.backref('preprocessed_versions', lazy=True))

    def to_dict(self, include_pipeline=False, include_log=False):
        d = {
            'id':          self.id,
            'user_id':     self.user_id,
            'dataset_id':  self.dataset_id,
            'name':        self.name,
            'file_path':   self.file_path,
            'file_hash':   self.file_hash,
            'rows_in':     self.rows_in,
            'rows_out':    self.rows_out,
            'cols_in':     self.cols_in,
            'cols_out':    self.cols_out,
            'created_at':  self.created_at.isoformat() if self.created_at else None,
        }
        if include_pipeline:
            d['pipeline'] = json.loads(self.pipeline_json) if self.pipeline_json else []
        if include_log:
            d['preprocessing_log'] = json.loads(self.preprocessing_log) if self.preprocessing_log else {}
        return d
