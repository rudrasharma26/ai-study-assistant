"""Versioned Supabase workspaces on the existing devices schema.

A separate row preserves rollback to the original app. Legacy rows are read
once on first use and never updated. No global data cache or Google Forms.
"""

import base64
import hashlib
import json
from uuid import uuid4

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from postgrest.exceptions import APIError

from backend.learning import workspace


class Conflict(Exception):
    """The saved revision changed or is no longer accessible."""


def legacy_topics(value):
    if isinstance(value, str):
        value = json.loads(value)
    if not isinstance(value, list):
        return []
    return [
        {
            "topic": item["topic"][:160],
            "difficulty": item.get("difficulty", ""),
            "study_mode": item.get("study_mode", ""),
        }
        for item in value
        if isinstance(item, dict) and isinstance(item.get("topic"), str) and item["topic"].strip()
    ]


class WorkspaceStore:
    def __init__(self, client, email, secret):
        if not email or not secret:
            raise ValueError("Workspace identity or secret missing")
        self.client = client
        self.email = email
        self.row = "sv2:" + hashlib.sha256(email.strip().lower().encode()).hexdigest()
        key = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=("studyverse/workspace/v1/" + self.row).encode(),
        ).derive(secret.encode())
        self.cipher = Fernet(base64.urlsafe_b64encode(key))
        self.revision = None
        self.loaded = False

    def _read(self, owner):
        rows = self.client.table("devices").select("*").eq("user_id", owner).limit(1).execute().data
        if not isinstance(rows, list):
            raise ValueError("Unexpected database reply")
        return rows[0] if rows else None

    def load(self):
        self.loaded = False
        row = self._read(self.row)
        if row:
            decoded = json.loads(self.cipher.decrypt(row["history"][0].encode()))
            if decoded["version"] != 1 or not row["username"]:
                raise ValueError("Unknown workspace format")
            self.revision = row["username"]
        else:
            legacy = self._read(self.email) or {}
            decoded = workspace()
            decoded.update(
                history=legacy_topics(legacy.get("history"))[:10],
                favorites=legacy_topics(legacy.get("favourites")),
                streak=int(legacy.get("streak_count") or 0),
                last=legacy.get("last_active") or "",
            )
            self.revision = None
        self.loaded = True
        return decoded

    def save(self, book):
        if not self.loaded:
            raise Conflict("Load before saving")
        token = self.cipher.encrypt(json.dumps(book, ensure_ascii=False, separators=(",", ":")).encode())
        if len(token) > 4_000_000:
            raise ValueError("Workspace size limit reached")
        revision = uuid4().hex
        payload = {"username": revision, "history": [token.decode()]}
        table = self.client.table("devices")
        if self.revision is None:
            query = table.insert(
                {
                    **payload,
                    "user_id": self.row,
                    "favourites": [],
                    "streak_count": 0,
                    "last_active": book["last"],
                }
            )
        else:
            query = table.update(payload).eq("user_id", self.row).eq("username", self.revision)
        try:
            rows = query.execute().data
        except APIError as error:
            # Two new tabs can both read an empty account before its first insert.
            if self.revision is None and error.code == "23505":
                raise Conflict("Another session created this workspace") from error
            raise
        if not rows or rows[0].get("username") != revision:
            raise Conflict("Another session saved changes")
        self.revision = revision
