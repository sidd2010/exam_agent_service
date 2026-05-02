import os


class Config:
    APP_NAME = os.getenv("APP_NAME", "interactive_exam_service")
    DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
    JSON_SORT_KEYS = False

    ADK_APP_NAME = os.getenv("ADK_APP_NAME", "interactive_exam_agent")
    DEFAULT_USER_ID = os.getenv("DEFAULT_USER_ID", "anonymous")
    OUTPUT_DIR = os.getenv("OUTPUT_DIR", "output")

    SSE_RETRY_MS = int(os.getenv("SSE_RETRY_MS", "3000"))