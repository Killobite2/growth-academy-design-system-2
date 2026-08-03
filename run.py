"""Dev-server entrypoint: `python run.py` (the npm-run-dev equivalent)."""

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

if __name__ == "__main__":
    create_app().run(debug=True)
