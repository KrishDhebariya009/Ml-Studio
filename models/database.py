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


class Experiment(db.Model):
    __tablename__ = 'experiments'
    id                   = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id              = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    # ── Source: ONE of the two below must be set ──────────────────────────────
    # source_type='preprocessed' → preprocessed_id is used (went through our pipeline)
    # source_type='dataset'      → dataset_id is used (user's already-clean file)
    preprocessed_id      = db.Column(db.Integer, db.ForeignKey('preprocessed_datasets.id'), nullable=True)
    dataset_id           = db.Column(db.Integer, db.ForeignKey('datasets.id'), nullable=True)
    source_type          = db.Column(db.String(20), default='preprocessed')  # 'preprocessed'|'dataset'

    name                 = db.Column(db.String(255), nullable=False)
    problem_type         = db.Column(db.String(50), nullable=False)
    target_column        = db.Column(db.String(255))
    train_size           = db.Column(db.Float, default=0.8)
    random_state         = db.Column(db.Integer, default=42)
    shuffle              = db.Column(db.Boolean, default=True)
    stratify             = db.Column(db.Boolean, default=False)
    selected_models_json = db.Column(db.Text, nullable=False)
    status               = db.Column(db.String(20), default='created')
    error_message        = db.Column(db.Text)
    created_at           = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at           = db.Column(db.DateTime, default=datetime.utcnow)

    user         = db.relationship('User', backref=db.backref('experiments', lazy=True))
    preprocessed = db.relationship('PreprocessedDataset', foreign_keys=[preprocessed_id],
                                   backref=db.backref('experiments', lazy=True))
    raw_dataset  = db.relationship('Dataset', foreign_keys=[dataset_id],
                                   backref=db.backref('direct_experiments', lazy=True))
    results      = db.relationship('ExperimentResult', backref='experiment',
                                   cascade='all, delete-orphan', lazy=True)

    def to_dict(self):
        return {
            'id':               self.id,
            'user_id':          self.user_id,
            'source_type':      self.source_type,
            'preprocessed_id':  self.preprocessed_id,
            'dataset_id':       self.dataset_id,
            'name':             self.name,
            'problem_type':     self.problem_type,
            'target_column':    self.target_column,
            'train_size':       self.train_size,
            'test_size':        round(1.0 - (self.train_size or 0.8), 2),
            'random_state':     self.random_state,
            'shuffle':          self.shuffle,
            'stratify':         self.stratify,
            'selected_models':  json.loads(self.selected_models_json) if self.selected_models_json else [],
            'status':           self.status,
            'error_message':    self.error_message,
            'created_at':       self.created_at.isoformat() if self.created_at else None,
            'updated_at':       self.updated_at.isoformat() if self.updated_at else None,
        }


class ExperimentResult(db.Model):
    __tablename__ = 'experiment_results'
    id                     = db.Column(db.Integer, primary_key=True, autoincrement=True)
    experiment_id          = db.Column(db.Integer, db.ForeignKey('experiments.id'), nullable=False)
    model_name             = db.Column(db.String(100), nullable=False)
    metrics_json           = db.Column(db.Text)        # full metrics dict as JSON
    feature_importance_json= db.Column(db.Text)        # {type, features:[{name,importance}]}
    model_file_path        = db.Column(db.String(500)) # relative path to .pkl
    training_time          = db.Column(db.Float)       # seconds
    status                 = db.Column(db.String(20), default='pending')  # completed/failed
    error_message          = db.Column(db.Text)
    created_at             = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id':                    self.id,
            'experiment_id':         self.experiment_id,
            'model_name':            self.model_name,
            'metrics':               json.loads(self.metrics_json) if self.metrics_json else {},
            'feature_importance':    json.loads(self.feature_importance_json) if self.feature_importance_json else None,
            'model_file_path':       self.model_file_path,
            'training_time':         self.training_time,
            'status':                self.status,
            'error_message':         self.error_message,
            'created_at':            self.created_at.isoformat() if self.created_at else None,
        }
