# Vercel entry for the unbot GitHub App. Webhook URL: https://<your-project>.vercel.app/api
# The app itself lives in app/unbot_app.py; see app/README.md.
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))

from unbot_app import app  # noqa: E402,F401

__all__ = ["app"]
