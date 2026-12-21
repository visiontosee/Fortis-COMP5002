"""Tests for the two security fixes (troubleshooting log entry 10/11):

1. /api/open-external only opens trusted sites (it used to open any http(s) URL).
2. No wildcard CORS, so other websites can't read Fortis's local API
   (checked before the fix with curl: "access-control-allow-origin: *").
"""
import pytest
from fastapi.testclient import TestClient

import server.app as server_app


@pytest.fixture
def client(monkeypatch):
    opened = []
    monkeypatch.setattr(server_app.webbrowser, "open", lambda url: opened.append(url))
    with TestClient(server_app.app) as c:
        c.opened = opened
        yield c


def _open(client, url):
    return client.post("/api/open-external", json={"url": url})


# ---- trusted links are opened ----------------------------------------------------

@pytest.mark.parametrize("url", [
    "https://attack.mitre.org/techniques/T1203/",
    "https://cwe.mitre.org/data/definitions/89.html",
    "https://owasp.org/Top10/2025/",
    "https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final",
    "http://127.0.0.1:8757/report/download/report.docx",
])
def test_trusted_links_are_opened(client, url):
    assert _open(client, url).status_code == 200


# ---- everything else is refused ----------------------------------------------------

@pytest.mark.parametrize("url", [
    "https://evil.example.com/login",                 # untrusted site
    "https://attack.mitre.org.evil.com/",             # look-alike domain
    "https://attack.mitre.org@evil.com/",             # trick with user info
    "http://attack.mitre.org/techniques/T1203/",      # not https
    "https://attack.mitre.org:8443/",                 # unusual port
    "http://127.0.0.1:8757/engagements",              # local, but not a report download
])
def test_untrusted_links_are_refused(client, url):
    resp = _open(client, url)
    assert resp.status_code == 403
    assert client.opened == []


def test_non_web_links_still_rejected(client):
    assert _open(client, "file:///C:/Windows/System32/").status_code == 400


# ---- CORS ---------------------------------------------------------------------------

def test_other_websites_get_no_cors_permission(client):
    resp = client.get("/engagements", headers={"Origin": "https://example.com"})
    assert "access-control-allow-origin" not in {k.lower() for k in resp.headers}


def test_fortis_ui_still_works_without_cors(client):
    # the app's own requests have no foreign Origin, like the real UI
    resp = client.post("/engagements", json={"client_name": "Sec Co", "engagement_name": "CORS"})
    assert resp.status_code == 200