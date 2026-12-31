import os

import httpx


def verify_token(token: str | None) -> bool:
    if not token:
        return False

    cloudflare_turnstile_secret_key = os.environ.get('CLOUDFLARE_TURNSTILE_SECRET_KEY', '')

    url = 'https://challenges.cloudflare.com/turnstile/v0/siteverify'
    payload = {
        'secret': cloudflare_turnstile_secret_key,
        'response': token,
    }

    try:
        with httpx.Client() as client:
            response = client.post(url, json=payload)
    except httpx.HTTPError as e:
        print(f"Cloudflare Turnstile verification unreachable: {e!r}")
        return False

    try:
        outcome = response.json()
    except ValueError:
        # siteverify occasionally answers with a non-JSON body; the visitor gets the failure page
        # with their fields kept rather than a 500.
        print(f"Cloudflare Turnstile verification returned non-JSON: "
              f"status={response.status_code} body={response.text[:200]!r}")
        return False

    if outcome.get('success'):
        return True

    print(f"Cloudflare Turnstile verification failed: {outcome}")
    return False
