"""Minimal Alpaca paper client. Credentials are loaded from the environment."""

import json
import os
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PAPER_URL = "https://paper-api.alpaca.markets"


class PaperClient:
    def __init__(self):
        self.headers = {
            "APCA-API-KEY-ID": os.environ["APCA_API_KEY_ID"],
            "APCA-API-SECRET-KEY": os.environ["APCA_API_SECRET_KEY"],
            "Content-Type": "application/json",
        }

    def request(self, path, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        request = Request(PAPER_URL + path, data=data, headers=self.headers)
        with urlopen(request, timeout=15) as response:
            return json.load(response)

    def find_order(self, client_order_id):
        query = urlencode({"client_order_id": client_order_id})
        try:
            return self.request("/v2/orders:by_client_order_id?" + query)
        except HTTPError as error:
            if error.code == 404:
                return None
            raise

    def submit_or_resume(self, order):
        existing = self.find_order(order["client_order_id"])
        if existing is not None:
            return existing
        return self.request("/v2/orders", order)

    def reconcile(self, client_order_id):
        order = self.find_order(client_order_id)
        if order is None:
            raise LookupError("Paper order not found")
        positions = self.request("/v2/positions")
        position = next(
            (item for item in positions if item["symbol"] == order["symbol"]),
            None,
        )
        return order, position
