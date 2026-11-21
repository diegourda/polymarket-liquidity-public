"""Optional read-only L2 trade request. No order submission code."""

import base64
import hashlib
import hmac
import os
import time


def own_trades(client):
    names = ("POLY_API_KEY", "POLY_API_SECRET", "POLY_API_PASSPHRASE", "POLY_ADDRESS")
    if not all(os.getenv(name) for name in names):
        return None
    stamp = str(int(time.time()))
    path = "/data/trades"
    signature = base64.urlsafe_b64encode(
        hmac.new(
            base64.urlsafe_b64decode(os.environ["POLY_API_SECRET"]),
            (stamp + "GET" + path).encode(),
            hashlib.sha256,
        ).digest()
    ).decode()
    headers = dict(
        POLY_ADDRESS=os.environ["POLY_ADDRESS"],
        POLY_SIGNATURE=signature,
        POLY_TIMESTAMP=stamp,
        POLY_API_KEY=os.environ["POLY_API_KEY"],
        POLY_PASSPHRASE=os.environ["POLY_API_PASSPHRASE"],
    )
    response = client.session.get(
        "https://clob.polymarket.com" + path, headers=headers, timeout=25
    )
    response.raise_for_status()
    return response.json()["data"]
