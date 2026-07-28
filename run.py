"""Dev-server entrypoint: `python run.py` (the npm-run-dev equivalent)."""

from app import create_app

if __name__ == "__main__":
    create_app().run(debug=True)
