from __future__ import annotations

import os
from typing import Any

import requests

YANDEX_COMPLETION_URL = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
DEFAULT_MODEL = "yandexgpt-lite"


class YandexGPTError(RuntimeError):
    pass


class YandexGPTClient:
    def __init__(
        self,
        folder_id: str | None = None,
        api_key: str | None = None,
        iam_token: str | None = None,
        model: str = DEFAULT_MODEL,
        temperature: float = 0.3,
        max_tokens: int = 1500,
    ) -> None:
        self.folder_id = folder_id or os.getenv("YC_FOLDER_ID")
        self.api_key = api_key or os.getenv("YC_API_KEY")
        self.iam_token = iam_token or os.getenv("YC_IAM_TOKEN")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    @property
    def configured(self) -> bool:
        return bool(self.folder_id and (self.api_key or self.iam_token))

    def _headers(self) -> dict[str, str]:
        if self.api_key:
            auth = f"Api-Key {self.api_key}"
        elif self.iam_token:
            auth = f"Bearer {self.iam_token}"
        else:
            raise YandexGPTError(
                "Задайте YC_API_KEY или YC_IAM_TOKEN и YC_FOLDER_ID в окружении"
            )
        return {
            "Content-Type": "application/json",
            "Authorization": auth,
            "x-folder-id": self.folder_id or "",
        }

    def complete(self, system: str, user: str) -> str:
        payload: dict[str, Any] = {
            "modelUri": f"gpt://{self.folder_id}/{self.model}",
            "completionOptions": {
                "stream": False,
                "temperature": self.temperature,
                "maxTokens": str(self.max_tokens),
            },
            "messages": [
                {"role": "system", "text": system},
                {"role": "user", "text": user},
            ],
        }
        response = requests.post(
            YANDEX_COMPLETION_URL,
            headers=self._headers(),
            json=payload,
            timeout=60,
        )
        if response.status_code != 200:
            raise YandexGPTError(f"YandexGPT HTTP {response.status_code}: {response.text[:500]}")

        data = response.json()
        try:
            return data["result"]["alternatives"][0]["message"]["text"]
        except (KeyError, IndexError) as exc:
            raise YandexGPTError(f"Неожиданный ответ API: {data}") from exc
