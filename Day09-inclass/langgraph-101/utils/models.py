"""
Model Initialization File

Configures the LLM model used throughout the workshop notebooks.

Default for this workshop: Google Gemini via Developer API
  (GOOGLE_API_KEY or GEMINI_API_KEY in .env).

Provider resolution order:
  1. GOOGLE_API_KEY / GEMINI_API_KEY  → google_genai
  2. OPENAI_API_KEY                  → openai
  3. ANTHROPIC_API_KEY               → anthropic

To force a specific provider, comment out the auto block and uncomment
one of the sections below.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

# utils/ → project root
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=_PROJECT_ROOT / ".env", override=True)


def _build_model():
    gemini_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    if gemini_key:
        # Gemini Developer API (API key) — NOT Vertex service-account mode
        return init_chat_model(f"google_genai:{gemini_model}")

    if os.getenv("OPENAI_API_KEY"):
        return init_chat_model(os.getenv("OPENAI_MODEL", "openai:gpt-4.1-mini"))

    if os.getenv("ANTHROPIC_API_KEY"):
        return init_chat_model(
            os.getenv("ANTHROPIC_MODEL", "anthropic:claude-haiku-4-5")
        )

    raise ValueError(
        "No LLM API key found. Set GOOGLE_API_KEY (or GEMINI_API_KEY) in "
        f"{_PROJECT_ROOT / '.env'} — or OPENAI_API_KEY / ANTHROPIC_API_KEY."
    )


# ---- Default (auto) -------------------------------------------------------
model = _build_model()


# ---- Force OpenAI ---------------------------------------------------------
# model = init_chat_model("openai:gpt-4.1-mini")


# ---- Force Anthropic ------------------------------------------------------
# model = init_chat_model("anthropic:claude-haiku-4-5")


# ---- Force Gemini (explicit) ----------------------------------------------
# model = init_chat_model("google_genai:gemini-2.5-flash")


# ---- Azure OpenAI ---------------------------------------------------------
# from langchain_openai import AzureChatOpenAI
# from azure.identity import InteractiveBrowserCredential
#
# credential = InteractiveBrowserCredential()
#
# def get_token():
#     token = credential.get_token("https://cognitiveservices.azure.com/.default")
#     return token.token
#
# model = AzureChatOpenAI(
#     azure_deployment="gpt-4o",
#     streaming=True,
# )


# ---- AWS Bedrock ----------------------------------------------------------
# from langchain_aws import ChatBedrockConverse
#
# model = ChatBedrockConverse(
#     aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
#     aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
#     region_name=os.getenv("AWS_REGION_NAME"),
#     provider="anthropic",
#     model_id=os.getenv("AWS_MODEL_ARN"),
# )


# ---- Google Vertex AI (service account, not API key) ----------------------
# if "GOOGLE_APPLICATION_CREDENTIALS" in os.environ:
#     cred_path = os.environ["GOOGLE_APPLICATION_CREDENTIALS"]
#     if not os.path.isabs(cred_path):
#         os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(
#             _PROJECT_ROOT / cred_path.lstrip("./")
#         )
# model = init_chat_model("google_vertexai:gemini-2.5-flash")
