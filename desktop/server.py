"""Serve the API and the built frontend from a single port."""

from __future__ import annotations

import threading


def serve(application, port: int, on_ready=None) -> None:
    """Block on a threaded server bound to the loopback interface."""
    from werkzeug.serving import make_server

    server = make_server("127.0.0.1", port, application, threaded=True)
    if on_ready is not None:
        on_ready(port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def serve_in_thread(application, port: int) -> threading.Thread:
    """Used by the tests: serve without taking over the calling thread."""
    thread = threading.Thread(target=serve, args=(application, port), daemon=True)
    thread.start()
    return thread
