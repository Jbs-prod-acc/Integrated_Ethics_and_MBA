"""Production WSGI entry point.

The complete application is initialized before Gunicorn marks a worker ready,
so the first user request does not become an application warm-up request.
"""

from app import create_app


app = create_app()
