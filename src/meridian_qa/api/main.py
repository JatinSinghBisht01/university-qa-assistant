"""ASGI entry point for the university QA API."""
from starlette.applications import Starlette
from starlette.routing import Route

from meridian_qa.api.qa import ask, evaluate_exchange


app = Starlette(routes=[Route("/ask", ask, methods=["POST"]),
                        Route("/eval", evaluate_exchange, methods=["POST"])])
