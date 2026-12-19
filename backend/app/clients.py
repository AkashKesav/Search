import time
from email.message import EmailMessage

import boto3

from .config import Settings, get_settings


class ModelError(Exception):
    pass


class StubModel:
    def converse(self, *, system, messages, tools=None):
        return {
            "output": {"message": {"role": "assistant", "content": [{"text": "Okay."}]}},
            "stopReason": "end_turn",
            "usage": {"inputTokens": 0, "outputTokens": 0},
        }


class BedrockModel:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._client = boto3.client("bedrock-runtime", region_name=settings.aws_region)

    def converse(self, *, system, messages, tools=None):
        kwargs = {
            "modelId": self._settings.bedrock_model_id,
            "messages": messages,
            "system": system,
            "inferenceConfig": {"maxTokens": 1500, "temperature": 0.2},
        }
        if tools:
            kwargs["toolConfig"] = {"tools": tools}
        if self._settings.guardrail_id:
            kwargs["guardrailConfig"] = {
                "guardrailIdentifier": self._settings.guardrail_id,
                "guardrailVersion": self._settings.guardrail_version or "DRAFT",
                "trace": "disabled",
            }
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                return self._client.converse(**kwargs)
            except Exception as exc:
                last_exc = exc
                time.sleep(0.2 * (attempt + 1))
        raise ModelError(str(last_exc))


class StubKBClient:
    def __init__(self) -> None:
        self.documents: dict[str, dict] = {}

    def upsert_document(self, job_id: str, text: str, metadata: dict) -> None:
        self.documents[job_id] = {"text": text, "metadata": dict(metadata)}

    def delete_document(self, job_id: str) -> None:
        self.documents.pop(job_id, None)

    def retrieve(self, query: str, filter_dict: dict | None = None, limit: int = 50) -> list[dict]:
        tokens = [t for t in (query or "").lower().split() if t]
        if not tokens:
            return []
        results = []
        for job_id, doc in self.documents.items():
            text = doc["text"].lower()
            score = sum(1 for token in tokens if token in text) / len(tokens)
            if score > 0:
                results.append(
                    {
                        "metadata": {**doc["metadata"], "jobId": job_id},
                        "score": score,
                        "content": {"text": doc["text"]},
                    }
                )
        results.sort(key=lambda r: r["score"], reverse=True)
        return results[:limit]


class BedrockKBClient:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._agent = boto3.client("bedrock-agent", region_name=settings.aws_region)
        self._runtime = boto3.client("bedrock-agent-runtime", region_name=settings.aws_region)

    def retrieve(self, query: str, filter_dict: dict | None = None, limit: int = 50) -> list[dict]:
        vector_config: dict = {"numberOfResults": limit}
        if filter_dict:
            vector_config["filter"] = filter_dict
        resp = self._runtime.retrieve(
            knowledgeBaseId=self._settings.knowledge_base_id,
            retrievalQuery={"text": query},
            retrievalConfiguration={"vectorSearchConfiguration": vector_config},
        )
        return resp.get("retrievalResults", [])

    def upsert_document(self, job_id: str, text: str, metadata: dict) -> None:
        attributes = []
        for key, value in metadata.items():
            if key == "jobId":
                continue
            attributes.append(_inline_attribute(key, value))
        document = {
            "content": {
                "dataSourceType": "CUSTOM",
                "custom": {
                    "customDocumentIdentifier": {"id": job_id},
                    "sourceType": "IN_LINE",
                    "inlineContent": {
                        "type": "TEXT",
                        "textContent": {"data": text},
                    },
                },
            },
            "metadata": {"type": "IN_LINE_ATTRIBUTE", "inlineAttributes": attributes},
        }
        self._agent.ingest_knowledge_base_documents(
            knowledgeBaseId=self._settings.knowledge_base_id,
            dataSourceId=self._settings.kb_data_source_id,
            documents=[document],
        )

    def delete_document(self, job_id: str) -> None:
        self._agent.delete_knowledge_base_documents(
            knowledgeBaseId=self._settings.knowledge_base_id,
            dataSourceId=self._settings.kb_data_source_id,
            documentIdentifiers=[
                {
                    "dataSourceType": "CUSTOM",
                    "custom": {"id": job_id},
                }
            ],
        )


def _inline_attribute(key: str, value) -> dict:
    if isinstance(value, bool):
        return {"key": key, "value": {"type": "BOOLEAN", "booleanValue": value}}
    if isinstance(value, (int, float)):
        return {"key": key, "value": {"type": "NUMBER", "numberValue": float(value)}}
    return {"key": key, "value": {"type": "STRING", "stringValue": str(value)}}


class StubEmailSender:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def send(self, to_address, subject, text_body, html_body, headers) -> dict:
        record = {
            "to": to_address,
            "subject": subject,
            "text": text_body,
            "html": html_body,
            "headers": dict(headers),
        }
        self.sent.append(record)
        return {"messageId": f"stub-{len(self.sent)}"}


class SesEmailSender:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._client = boto3.client("sesv2", region_name=settings.aws_region)

    def send(self, to_address, subject, text_body, html_body, headers) -> dict:
        message = EmailMessage()
        message["From"] = self._settings.ses_from_email
        message["To"] = to_address
        message["Subject"] = subject
        for key, value in headers.items():
            message[key] = value
        message.set_content(text_body)
        message.add_alternative(html_body, subtype="html")
        kwargs = {
            "FromEmailAddress": self._settings.ses_from_email,
            "Destination": {"ToAddresses": [to_address]},
            "Content": {"Raw": {"Data": message.as_bytes()}},
        }
        if self._settings.ses_configuration_set:
            kwargs["ConfigurationSetName"] = self._settings.ses_configuration_set
        return self._client.send_email(**kwargs)


_stub_model = StubModel()
_stub_kb = StubKBClient()
_stub_email = StubEmailSender()
_model_override = None
_kb_override = None
_email_override = None


def set_model_override(model) -> None:
    global _model_override
    _model_override = model


def set_kb_override(client) -> None:
    global _kb_override
    _kb_override = client


def set_email_override(sender) -> None:
    global _email_override
    _email_override = sender


def get_model(settings: Settings | None = None):
    if _model_override is not None:
        return _model_override
    settings = settings or get_settings()
    if settings.use_aws:
        return BedrockModel(settings)
    return _stub_model


def get_kb_client(settings: Settings | None = None):
    if _kb_override is not None:
        return _kb_override
    settings = settings or get_settings()
    if settings.use_aws and settings.knowledge_base_id:
        return BedrockKBClient(settings)
    return _stub_kb


def get_email_sender(settings: Settings | None = None):
    if _email_override is not None:
        return _email_override
    settings = settings or get_settings()
    if settings.use_aws:
        return SesEmailSender(settings)
    return _stub_email


def get_stub_kb() -> StubKBClient:
    return _stub_kb


def get_stub_email() -> StubEmailSender:
    return _stub_email


def reset_client_overrides() -> None:
    global _model_override, _kb_override, _email_override
    _model_override = None
    _kb_override = None
    _email_override = None
    _stub_kb.documents.clear()
    _stub_email.sent.clear()
