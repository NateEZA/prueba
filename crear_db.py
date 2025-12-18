# crear_db.py
from app import app, db
import os

print("Iniciando creación de base de datos...")

with app.app_context():
    db.create_all()
    print("¡Tablas creadas con éxito!")
    
    # Confirmar ubicación
    ruta = os.path.abspath("tienda_nueva.db")
    print(f"La base de datos debería estar en: {ruta}")
    
    if os.path.exists("tienda_nueva.db"):
        print("✅ CONFIRMADO: El archivo existe.")
    else:
        print("❌ ERROR: El archivo no se encuentra.")
        