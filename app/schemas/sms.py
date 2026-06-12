from pydantic import BaseModel


class SmsWebhookPayload(BaseModel):
    from_: str | None = None
    body: str
    timestamp: str | None = None

    model_config = {"populate_by_name": True}

    @classmethod
    def model_validate_flexible(cls, data: dict) -> "SmsWebhookPayload":
        normalized = dict(data)
        if "from" in normalized and "from_" not in normalized:
            normalized["from_"] = normalized.pop("from")
        return cls.model_validate(normalized)
