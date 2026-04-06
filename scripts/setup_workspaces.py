#!/usr/bin/env python3
"""Setup script to create test workspaces in preto-api for personas.

This script:
1. Signs up users for Sam, Alex, Jordan, Guarda, and Kai via preto-api REST endpoints
2. Creates API keys for each workspace
3. Configures guardrail settings for Guarda's workspace
4. Outputs the keys to stdout for copying to .env file

Usage:
    python scripts/setup_workspaces.py

Prerequisites:
    - preto-api running on http://localhost:8000
    - No authentication required for signup endpoint
"""

import os
import sys
from typing import Any

import httpx


# Persona configurations
PERSONAS = [
    {
        "name": "Sam",
        "email": "sam-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_SAM",
        "guardrails": None,
    },
    {
        "name": "Alex",
        "email": "alex-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_ALEX",
        "guardrails": None,
    },
    {
        "name": "Jordan",
        "email": "jordan-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_JORDAN",
        "guardrails": None,
    },
    {
        "name": "Guarda",
        "email": "guarda-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_GUARDA",
        # Content safety guardrails enabled in observe mode for Phase 2 testing.
        # Change guardrails_mode to "enforce" to test blocking behavior.
        "guardrails": {
            "guardrails_enabled": True,
            "guardrails_mode": "observe",
            "guardrails_pii_enabled": True,
            "guardrails_injection_enabled": True,
            "guardrails_toxicity_enabled": True,
        },
    },
    {
        "name": "Kai",
        "email": "kai-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_KAI",
        "guardrails": None,
    },
    {
        "name": "Coda",
        "email": "coda-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_CODA",
        "guardrails": None,
    },
    {
        "name": "Sela",
        "email": "sela-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_SELA",
        "guardrails": None,
    },
    {
        "name": "Zara",
        "email": "zara-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_ZARA",
        "guardrails": None,
    },
    {
        "name": "Rex",
        "email": "rex-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_REX",
        "guardrails": None,
    },
    {
        "name": "Maya",
        "email": "maya-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_MAYA",
        "guardrails": None,
    },
    {
        "name": "QuerySafe",
        "email": "querysafe-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_QUERYSAFE",
        "guardrails": None,
    },
    {
        "name": "HiringCube",
        "email": "hiringcube-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_HIRINGCUBE",
        "guardrails": None,
    },
    {
        "name": "HiringCube-Akash",
        "email": "Akash.verma@huntingcube.com",
        "password": "HiringCube2026!",
        "env_var": "PRETO_KEY_HIRINGCUBE_AKASH",
        "guardrails": None,
    },
    {
        "name": "Ashish",
        "email": "ashish-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_ASHISH",
        # PII masking enabled in enforce mode for Phase 3.1 testing.
        # Change guardrails_mode to "observe" to test detection-only behavior.
        "guardrails": {
            "guardrails_enabled": True,
            "guardrails_mode": "enforce",
            "guardrails_pii_enabled": True,
            "document_pii_masking_enabled": True,
        },
    },
    {
        "name": "Ashish-SalesChat",
        "email": "ashish.g@saleschat.pro",
        "password": "SalesChat2026!",
        "env_var": "PRETO_KEY_ASHISH_SALESCHAT",
        # PII masking in enforce mode for SalesChat BFSI Phase 3.1 simulations.
        "guardrails": {
            "guardrails_enabled": True,
            "guardrails_mode": "enforce",
            "guardrails_pii_enabled": True,
            "document_pii_masking_enabled": True,
        },
    },
]


def setup_workspace(
    base_url: str,
    name: str,
    email: str,
    password: str,
    guardrails: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Setup a workspace by signing up, creating an API key, and optionally configuring guardrails.

    Args:
        base_url: preto-api base URL (e.g., http://localhost:8000)
        name: Persona name
        email: User email
        password: User password
        guardrails: Optional guardrail settings to apply to this workspace

    Returns:
        Dict with 'email', 'api_key', 'workspace_id'
    """
    client = httpx.Client(base_url=base_url, timeout=30.0)

    try:
        # Step 1: Sign up user
        print(f"\n{'=' * 60}")
        print(f"Setting up workspace for {name}...")
        print(f"{'=' * 60}")

        signup_response = client.post(
            "/api/v1/auth/signup",
            json={
                "email": email,
                "password": password,
                "name": name,
            },
        )

        # Check if user already exists (409 Conflict or 400 with "already registered")
        user_exists = (
            signup_response.status_code == 409
            or (signup_response.status_code == 400 and "already registered" in signup_response.text.lower())
            or (signup_response.status_code == 500 and "already registered" in signup_response.text.lower())
        )

        if user_exists:
            # User already exists, try logging in
            print(f"⚠️  User {email} already exists, logging in instead...")
            login_response = client.post(
                "/api/v1/auth/login",
                json={
                    "email": email,
                    "password": password,
                },
            )
            login_response.raise_for_status()
            auth_data = login_response.json()
        else:
            signup_response.raise_for_status()
            auth_data = signup_response.json()

        # Extract JWT token
        access_token = auth_data.get("access_token")
        if not access_token:
            raise ValueError(f"No access_token in response: {auth_data}")

        print(f"✅ Authenticated as {email}")

        # Step 2: Create API key
        # Add Authorization header with JWT token
        headers = {"Authorization": f"Bearer {access_token}"}

        key_response = client.post(
            "/api/v1/keys/preto",
            headers=headers,
            json={
                "name": f"{name} Playground Key",
                "description": "API key for preto-playground simulations",
            },
        )
        key_response.raise_for_status()
        key_data = key_response.json()

        # Extract API key (shown only once)
        api_key = key_data.get("key") or key_data.get("api_key")
        workspace_id = key_data.get("workspace_id")

        if not api_key:
            raise ValueError(f"No api_key in response: {key_data}")

        print(f"✅ Created API key: {api_key[:20]}...")
        print(f"   Workspace ID: {workspace_id}")

        # Step 3: Apply guardrail settings if specified
        if guardrails and workspace_id:
            print(f"\nConfiguring guardrails for {name}...")
            settings_response = client.patch(
                "/api/v1/settings/workspace",
                headers=headers,
                json=guardrails,
            )
            if settings_response.status_code in (200, 204):
                print(f"✅ Guardrails configured:")
                for k, v in guardrails.items():
                    print(f"   {k}: {v}")
            else:
                print(
                    f"⚠️  Could not apply guardrail settings "
                    f"(HTTP {settings_response.status_code}): {settings_response.text[:200]}\n"
                    f"   Configure manually in preto-api settings: {guardrails}"
                )

        return {
            "name": name,
            "email": email,
            "api_key": api_key,
            "workspace_id": workspace_id,
        }

    except httpx.HTTPStatusError as e:
        print(f"❌ HTTP error: {e.response.status_code}")
        print(f"   Response: {e.response.text}")
        raise
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        raise
    finally:
        client.close()


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Setup preto-playground workspaces")
    parser.add_argument("--only", metavar="NAME", help="Only create workspace for this persona name (case-insensitive)")
    args = parser.parse_args()

    # Get preto-api URL from environment or use default
    base_url = os.environ.get("PRETO_API_URL", "http://localhost:8000")

    # Filter personas if --only is specified
    personas_to_run = PERSONAS
    if args.only:
        personas_to_run = [p for p in PERSONAS if p["name"].lower() == args.only.lower()]
        if not personas_to_run:
            available = ", ".join(p["name"] for p in PERSONAS)
            print(f"❌ No persona named '{args.only}'. Available: {available}")
            sys.exit(1)

    print(f"\n{'=' * 60}")
    print("Preto Playground - Workspace Setup")
    print(f"{'=' * 60}")
    print(f"\npreto-api URL: {base_url}")
    names = ", ".join(p["name"] for p in personas_to_run)
    print(f"Creating workspaces for: {names}\n")

    # Check if preto-api is running (try /health or just check connectivity)
    try:
        response = httpx.get(f"{base_url}/health", timeout=5.0)
        # Accept both 200 OK and 404 Not Found (endpoint exists but route not found)
        if response.status_code in [200, 404]:
            print("✅ preto-api is running\n")
        else:
            response.raise_for_status()
    except httpx.ConnectError as e:
        print(f"❌ Cannot connect to preto-api: {str(e)}")
        print(f"\nMake sure preto-api is running on {base_url}")
        sys.exit(1)
    except Exception as e:
        # Other errors (timeout, etc.) but not connectivity - proceed anyway
        print(f"⚠️  Could not verify preto-api health (continuing anyway): {str(e)}\n")

    # Setup each workspace
    results = []
    for persona in personas_to_run:
        try:
            result = setup_workspace(
                base_url=base_url,
                name=persona["name"],
                email=persona["email"],
                password=persona["password"],
                guardrails=persona.get("guardrails"),
            )
            result["env_var"] = persona["env_var"]
            results.append(result)
        except Exception as e:
            print(f"\n❌ Failed to setup workspace for {persona['name']}: {str(e)}")
            # Continue with other personas

    # Print summary
    if results:
        print(f"\n{'=' * 60}")
        print("Setup Complete!")
        print(f"{'=' * 60}\n")

        print("Copy these lines to your .env file:\n")
        for result in results:
            print(f"{result['env_var']}={result['api_key']}")

        print(f"\n{'=' * 60}")
        print("Next Steps:")
        print(f"{'=' * 60}\n")
        print("1. Copy the API keys above to your .env file")
        print("2. Add your OpenAI API key to .env: OPENAI_API_KEY=sk-...")
        print("   OR store it in preto-web for each workspace (Settings → Provider Keys)")
        print("3. Start creating personas in Django Admin: http://localhost:8001/admin/")
        print("4. Run simulations with: make run RUN_ID=<id>\n")
    else:
        print(f"\n❌ No workspaces were created successfully")
        sys.exit(1)


if __name__ == "__main__":
    main()
