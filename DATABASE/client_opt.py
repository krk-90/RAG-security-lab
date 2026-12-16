import os

from dotenv import load_dotenv
from supabase import create_client


def get_supabase_client():
    load_dotenv()

    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY") or os.environ.get(
        "supabase_service_role_key"
    )
    if not url or not key:
        raise RuntimeError(
            "Set SUPABASE_URL and SUPABASE_KEY (or supabase_service_role_key) "
            "in the environment or .env file."
        )
    return create_client(url, key)