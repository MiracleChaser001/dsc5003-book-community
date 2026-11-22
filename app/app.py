"""Application entry point.

Run from the project root, with the virtual environment activated:
    python -m app.app
or:
    python -m flask --app app.app run --host 127.0.0.1 --port 5000

Configure a real FLASK_SECRET_KEY in the project .env before starting.
Business endpoints become available as their modules export a Blueprint bp.
"""

from . import create_app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
