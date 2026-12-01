import os
from functools import wraps

import jwt
from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman

app = Flask(__name__)
app.config["DEBUG"] = False
app.config["DATABASE_URL"] = os.environ["DATABASE_URL"]
JWT_SECRET = os.environ["JWT_SECRET"]


@app.before_request
def ignore_forwarded_proto():
    # The lab serves TLS directly, so clients cannot set the request scheme.
    request.environ.pop("HTTP_X_FORWARDED_PROTO", None)


Talisman(
    app,
    force_https=True,
    strict_transport_security=True,
    content_security_policy={"default-src": "'none'"},
)


def decode_token(token):
    return jwt.decode(token, JWT_SECRET, algorithms=["HS256"], options={"require": ["sub", "exp"]})


def client_key():
    authorization = request.headers.get("Authorization", "")
    if authorization.startswith("Bearer "):
        try:
            claims = decode_token(authorization[7:])
            return f"user:{claims['sub']}"
        except jwt.PyJWTError:
            pass
    return f"ip:{get_remote_address()}"


limiter = Limiter(
    key_func=client_key,
    app=app,
    storage_uri=os.environ.get("REDIS_URL", "redis://redis:6379"),
)


def jwt_required(handler):
    @wraps(handler)
    def wrapper(*args, **kwargs):
        authorization = request.headers.get("Authorization", "")
        if not authorization.startswith("Bearer ") or not authorization[7:]:
            return jsonify(err="missing token"), 401
        try:
            g.user = decode_token(authorization[7:])
        except jwt.PyJWTError:
            return jsonify(err="invalid token"), 401
        return handler(*args, **kwargs)

    return wrapper


@app.post("/items")
@limiter.limit("10/minute")
@jwt_required
def create_item():
    body = request.get_json(silent=True)
    name = body.get("name") if isinstance(body, dict) else None
    if not isinstance(name, str) or not 1 <= len(name) <= 64:
        return {"err": "invalid name"}, 400
    return {"id": 42, "name": name}, 201
