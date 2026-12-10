#!/usr/bin/env python3
"""Check a Cloudflare API token before the VPS disk is replaced.

usage: cloudflare_preflight.py <node domain>   (the token is read from stdin)

Caddy obtains the certificate for <node domain> through the ACME DNS-01
challenge, which writes a TXT record into the Cloudflare zone of that name.
This script proves the same token can do that now: it finds the zone (the
longest suffix of the name that the token can see), then creates and deletes a
short-lived TXT record in it.  It prints one JSON object; on any failure it
holds "error" and the exit status is 1.  The token itself is never printed.
"""

import json
import os
import secrets
import sys
import urllib.error
import urllib.request

API = os.environ.get("CF_API_BASE", "https://api.cloudflare.com/client/v4")


def fail(message):
    print(json.dumps({"error": message}))
    sys.exit(1)


def call(token, method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        try:
            payload = json.load(error)
        except ValueError:
            payload = {}
        messages = "; ".join(
            f"{item.get('code')}: {item.get('message')}" for item in payload.get("errors") or []
        )
        fail(f"Cloudflare API {method} {path.split('?')[0]} returned HTTP {error.code}: {messages or error.reason}")
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        fail(f"Cloudflare API is unreachable from the controller: {error}")


name = sys.argv[1].strip().lower().rstrip(".") if len(sys.argv) > 1 else ""
token = sys.stdin.read().strip()
if not name or not token:
    fail("usage: cloudflare_preflight.py <node domain> with the token on stdin")

base = name[2:] if name.startswith("*.") else name
labels = base.split(".")

zone = None
for start in range(len(labels) - 1):
    candidate = ".".join(labels[start:])
    found = call(token, "GET", f"/zones?name={candidate}").get("result") or []
    if found:
        zone = found[0]
        break
if zone is None:
    fail(
        f"no Cloudflare zone for {base} is visible to this token; it needs "
        "Zone:Read and DNS:Edit on the zone that holds the name"
    )

record_name = f"_caddy-preflight-{secrets.token_hex(4)}.{base}"
created = call(
    token,
    "POST",
    f"/zones/{zone['id']}/dns_records",
    {"type": "TXT", "name": record_name, "content": "\"remna-chr preflight\"", "ttl": 60},
)
record_id = (created.get("result") or {}).get("id")
if not record_id:
    fail(f"the token could not create a TXT record in zone {zone['name']}")
call(token, "DELETE", f"/zones/{zone['id']}/dns_records/{record_id}")

print(json.dumps({"zone": zone["name"], "zone_id": zone["id"], "checked_record": record_name}))
