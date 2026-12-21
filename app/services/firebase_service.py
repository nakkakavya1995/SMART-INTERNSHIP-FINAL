
import json
from pathlib import Path

import firebase_admin
from firebase_admin import auth, credentials

from app.config import settings


def get_firebase_app():
    try:
        return firebase_admin.get_app()
    except ValueError:
        pass

    service_account_path = (settings.FIREBASE_SERVICE_ACCOUNT_PATH or "").strip()
    service_account_json = (settings.FIREBASE_SERVICE_ACCOUNT_JSON or "").strip()

    if service_account_path:
        service_account_file = Path(service_account_path)

        if not service_account_file.is_file():
            raise FileNotFoundError(
                f"Firebase service-account file was not found at {service_account_path}. "
                "Upload it under Render Secret Files or set FIREBASE_SERVICE_ACCOUNT_JSON."
            )

        with service_account_file.open("r", encoding="utf-8") as file:
            service_account_data = json.load(file)

        credential = credentials.Certificate(str(service_account_file))

    elif service_account_json:
        service_account_data = json.loads(service_account_json)
        credential = credentials.Certificate(service_account_data)

    else:
        raise RuntimeError(
            "Firebase Admin credentials are missing. "
            "Set FIREBASE_SERVICE_ACCOUNT_PATH (with a Secret File) "
            "or FIREBASE_SERVICE_ACCOUNT_JSON in Render Environment."
        )

    service_account_project = service_account_data.get("project_id")

    if not service_account_project:
        raise RuntimeError(
            "Firebase service-account JSON has no project_id."
        )

    configured_project = settings.FIREBASE_PROJECT_ID

    if (
        configured_project
        and configured_project != service_account_project
    ):
        raise RuntimeError(
            "Firebase project ID does not match the service account."
        )

    return firebase_admin.initialize_app(
        credential,
        options={
            "projectId": service_account_project
        }
    )


def verify_firebase_token(id_token: str):
    if not id_token or not id_token.strip():
        raise ValueError("Firebase ID token is required.")

    firebase_app = get_firebase_app()

    return auth.verify_id_token(
        id_token,
        app=firebase_app,
        check_revoked=True
    )
