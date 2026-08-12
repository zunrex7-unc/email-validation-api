"""
Email Validation API — marketplace-ready (RapidAPI-friendly)
Run: python email_api.py   (serves on :5001)

Checks performed:
  - syntax        RFC-compliant format
  - normalized    canonical form of the address
  - domain        the domain part
  - mx_found      does the domain have MX (mail) records?
  - mx_records    list of mail servers (up to 5)
  - disposable    is it a throwaway/temp-mail domain?
  - role_based    is it a role address (info@, admin@, support@ ...)?
  - free_provider is it gmail/outlook/yahoo/etc.?
  - score         0-100 confidence the address is deliverable-ish
  - result        deliverable | risky | undeliverable

Endpoints:
  GET  /health
  GET  /validate?email=<addr>
  POST /validate         {"email":"<addr>"}
  POST /validate/batch   {"emails":["a@x.com","b@y.com", ...]}  (max 100)
"""
from flask import Flask, request, jsonify
from email_validator import validate_email, EmailNotValidError
import dns.resolver

app = Flask(__name__)

# Common disposable / temp-mail domains (trim/extend as you like).
DISPOSABLE = {
    "mailinator.com", "guerrillamail.com", "10minutemail.com", "temp-mail.org",
    "tempmail.com", "throwawaymail.com", "yopmail.com", "getnada.com",
    "trashmail.com", "sharklasers.com", "dispostable.com", "maildrop.cc",
    "fakeinbox.com", "mailnesia.com", "mohmal.com", "emailondeck.com",
    "tempinbox.com", "spam4.me", "guerrillamail.info", "grr.la",
}

FREE_PROVIDERS = {
    "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "live.com",
    "aol.com", "icloud.com", "protonmail.com", "proton.me", "gmx.com",
    "mail.com", "zoho.com", "yandex.com", "msn.com",
}

ROLE_LOCALPARTS = {
    "admin", "administrator", "info", "support", "sales", "contact",
    "help", "billing", "office", "team", "hello", "service", "noreply",
    "no-reply", "postmaster", "webmaster", "abuse", "marketing", "hr",
}

_resolver = dns.resolver.Resolver()
_resolver.timeout = 3.0
_resolver.lifetime = 3.0


def _err(msg, code=400):
    return jsonify({"error": msg}), code


def _mx_lookup(domain):
    try:
        answers = _resolver.resolve(domain, "MX")
        hosts = sorted(
            [(r.preference, str(r.exchange).rstrip(".")) for r in answers]
        )
        return True, [h for _, h in hosts][:5]
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN,
            dns.resolver.NoNameservers, dns.exception.Timeout):
        return False, []
    except Exception:
        return False, []


def _check(email):
    email = (email or "").strip()
    if not email:
        return {"email": email, "syntax": False, "result": "undeliverable",
                "score": 0, "reason": "empty"}

    # Syntax + normalization (no live deliverability probe here).
    try:
        v = validate_email(email, check_deliverability=False)
        normalized = v.normalized
        domain = v.domain.lower()
        local = v.local_part.lower()
    except EmailNotValidError as e:
        return {"email": email, "syntax": False, "result": "undeliverable",
                "score": 0, "reason": str(e)}

    mx_found, mx_records = _mx_lookup(domain)
    disposable = domain in DISPOSABLE
    role_based = local in ROLE_LOCALPARTS
    free_provider = domain in FREE_PROVIDERS

    # Simple scoring model.
    score = 100
    if not mx_found:
        score -= 70
    if disposable:
        score -= 60
    if role_based:
        score -= 15

    score = max(0, min(100, score))
    if not mx_found or disposable:
        result = "undeliverable"
    elif score >= 70:
        result = "deliverable"
    else:
        result = "risky"

    return {
        "email": email,
        "normalized": normalized,
        "domain": domain,
        "syntax": True,
        "mx_found": mx_found,
        "mx_records": mx_records,
        "disposable": disposable,
        "role_based": role_based,
        "free_provider": free_provider,
        "score": score,
        "result": result,
    }


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "email-validation-api", "version": "1.0"})


@app.route("/")
def home():
    return jsonify({
        "service": "Email Validation API",
        "endpoints": {
            "GET /validate?email=<addr>": "validate one email",
            "POST /validate": "JSON {'email':'<addr>'}",
            "POST /validate/batch": "JSON {'emails':[...]} (max 100)",
            "GET /health": "health check",
        },
        "checks": ["syntax", "mx_found", "disposable", "role_based",
                   "free_provider", "score", "result"],
        "example": "/validate?email=test@gmail.com",
    })


@app.route("/validate", methods=["GET", "POST"])
def validate():
    if request.method == "POST":
        email = (request.get_json(silent=True) or {}).get("email")
    else:
        email = request.args.get("email")
    if not email:
        return _err("Missing 'email' parameter")
    resp = jsonify(_check(email))
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@app.route("/validate/batch", methods=["POST"])
def validate_batch():
    body = request.get_json(silent=True) or {}
    emails = body.get("emails")
    if not isinstance(emails, list) or not emails:
        return _err("Provide a non-empty 'emails' array")
    if len(emails) > 100:
        return _err("Max 100 emails per batch")
    results = [_check(e) for e in emails]
    return jsonify({"count": len(results), "results": results})


@app.errorhandler(404)
def nf(e):
    return _err("Not found. See / for endpoints.", 404)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
