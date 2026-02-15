#!/usr/bin/env python3
"""Setup script to create test workspaces in preto-api for personas.

This script:
1. Signs up users for Sam, Alex, and Jordan via preto-api REST endpoints
2. Creates API keys for each workspace
3. Outputs the keys to stdout for copying to .env file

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
    },
    {
        "name": "Alex",
        "email": "alex-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_ALEX",
    },
    {
        "name": "Jordan",
        "email": "jordan-playground@example.com",
        "password": "PlaygroundTest123!",
        "env_var": "PRETO_KEY_JORDAN",
    },
]


def setup_workspace(
    base_url: str,
    name: str,
    email: str,
    password: str,
) -> dict[str, Any]:
    """Setup a workspace by signing up and creating an API key.

    Args:
        base_url: preto-api base URL (e.g., http://localhost:8000)
        name: Persona name
        email: User email
        password: User password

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
    # Get preto-api URL from environment or use default
    base_url = os.environ.get("PRETO_API_URL", "http://localhost:8000")

    print(f"\n{'=' * 60}")
    print("Preto Playground - Workspace Setup")
    print(f"{'=' * 60}")
    print(f"\npreto-api URL: {base_url}")
    print("Creating test workspaces for Sam, Alex, and Jordan...\n")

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
    for persona in PERSONAS:
        try:
            result = setup_workspace(
                base_url=base_url,
                name=persona["name"],
                email=persona["email"],
                password=persona["password"],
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
