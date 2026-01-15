import os
class Config:
    SECRET_KEY = 'dev-key-change-in-prod'
    # USE ABSOLUTE PATH - FIXES "unable to open database file"
    SQLALCHEMY_DATABASE_URI = 'sqlite:///postify.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = 'static/uploads'
