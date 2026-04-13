import uuid
from datetime import datetime

from sqlalchemy.dialects.postgresql import JSONB, UUID

from pkg.sqlalchemy import db


class Dataset(db.Model):
    __tablename__ = "dataset"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = db.Column(db.String(100), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.now)


class UploadFile(db.Model):
    __tablename__ = "upload_file"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = db.Column(db.String(255))
    key = db.Column(db.String(512))
    extension = db.Column(db.String(20))
    size = db.Column(db.Integer)
    mime_type = db.Column(db.String(100))
    storage_backend = db.Column(db.String(32), default="local")
    created_at = db.Column(db.DateTime, default=datetime.now)


class Document(db.Model):
    __tablename__ = "document"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dataset_id = db.Column(UUID(as_uuid=True), db.ForeignKey("dataset.id"), index=True)
    upload_file_id = db.Column(UUID(as_uuid=True), db.ForeignKey("upload_file.id"))
    name = db.Column(db.String(255))
    text_content = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(50), default="waiting")
    enabled = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.now)

    upload_file = db.relationship("UploadFile", backref="documents")
    dataset = db.relationship("Dataset", backref="documents")


class Segment(db.Model):
    __tablename__ = "segment"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = db.Column(UUID(as_uuid=True), db.ForeignKey("document.id"), index=True)
    dataset_id = db.Column(UUID(as_uuid=True), db.ForeignKey("dataset.id"), index=True)
    node_id = db.Column(db.String(64), unique=True)
    content = db.Column(db.Text)
    keywords = db.Column(JSONB)
    created_at = db.Column(db.DateTime, default=datetime.now)

    document = db.relationship("Document", backref="segments")
    dataset = db.relationship("Dataset", backref="segments")


class ChatSession(db.Model):
    __tablename__ = "chat_session"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)
    messages = db.relationship("ChatMessage", backref="session", cascade="all, delete-orphan")


class ChatMessage(db.Model):
    __tablename__ = "chat_message"

    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = db.Column(UUID(as_uuid=True), db.ForeignKey("chat_session.id"), nullable=False)
    role = db.Column(db.String(20))
    content = db.Column(db.Text)
    images = db.Column(JSONB, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
