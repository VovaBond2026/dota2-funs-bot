"""Minimal Twitch Helix API client (standard library only)."""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.twitch.tv/helix"
TOKEN_URL = "https://id.twitch.tv/oauth2/token"


def load_dotenv(path=".env"):
    """Load KEY=VALUE lines from a .env file into os.environ (if present).

    Also strips stray spaces / byte-order marks from secrets already in the
    environment (a BOM in a header value breaks HTTP requests).
    """
    for k, v in list(os.environ.items()):
        if k.endswith(("_KEY", "_SECRET", "_ID")) and v != v.strip().lstrip("﻿"):
            os.environ[k] = v.strip().lstrip("﻿")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


class Twitch:
    def __init__(self, client_id, client_secret):
        if not client_id or not client_secret:
            raise SystemExit(
                "TWITCH_CLIENT_ID / TWITCH_CLIENT_SECRET are not set. "
                "Copy .env.example to .env and fill them in."
            )
        self.client_id = client_id
        self.client_secret = client_secret
        self.token = None

    def _auth(self):
        body = urllib.parse.urlencode({
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "client_credentials",
        }).encode()
        with urllib.request.urlopen(TOKEN_URL, data=body, timeout=30) as r:
            self.token = json.load(r)["access_token"]

    def get(self, path, params):
        """GET a Helix endpoint. params is a list of (key, value) pairs."""
        if self.token is None:
            self._auth()
        url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
        for attempt in range(3):
            req = urllib.request.Request(url, headers={
                "Client-Id": self.client_id,
                "Authorization": f"Bearer {self.token}",
            })
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code == 401 and attempt == 0:
                    self._auth()
                    continue
                if e.code == 429:
                    time.sleep(2 + attempt * 3)
                    continue
                raise
        raise RuntimeError(f"Twitch API failed: {path}")

    def users(self, logins):
        data = self.get("users", [("login", l) for l in logins])["data"]
        return {u["login"].lower(): u for u in data}

    def live_streams(self, user_ids):
        data = self.get("streams", [("user_id", i) for i in user_ids] + [("first", "100")])["data"]
        return {s["user_id"]: s for s in data}

    def latest_vod(self, user_id):
        data = self.get("videos", [("user_id", user_id), ("type", "archive"), ("first", "1")])["data"]
        return data[0] if data else None

    def clips(self, broadcaster_id, started_at, ended_at=None, first=20):
        params = [("broadcaster_id", broadcaster_id), ("started_at", started_at), ("first", str(first))]
        if ended_at:
            params.append(("ended_at", ended_at))
        return self.get("clips", params)["data"]
