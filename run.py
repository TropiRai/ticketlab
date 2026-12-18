"""Punto de entrada.  Desarrollo:  python run.py     Uso en la escuela:  python serve.py"""
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
