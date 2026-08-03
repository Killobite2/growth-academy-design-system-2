"""
SQLAlchemy singleton, kept in its own module (rather than __init__.py or
models.py) to avoid circular imports between the app factory and the models.
"""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
