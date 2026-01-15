from app import app, db
import os

# Create database file directly in project root
open('postify.db', 'a').close()
os.chmod('postify.db', 0o666)

with app.app_context():
    db.create_all()
    
print("✅ Database created at postify.db!")
app.run(debug=True, port=5000)
