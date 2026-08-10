"""How we talk to a judge model.

Anything with a .complete(prompt) -> str method works, so the panel can be unit
tested offline and swapped between vendors without touching judge.py.
"""

from typing import Any, Protocol

try:
    from dotenv import load_dotenv

    load_dotenv()  # reads .env into the environment so ANTHROPIC_API_KEY is set
except ImportError:
    pass  # dotenv is only needed for AnthropicClient; StubClient works without it


class JudgeClient(Protocol):
    model_id: str

    def complete(self, prompt: str) -> str:
        """Return the model's raw reply. Callers expect JSON — see judge.py."""
        ...


class StubClient:
    """Fixed reply, so the demo and tests run with no API key."""

    def __init__(self, model_id: str = "stub", score: float = 0.8):
        self.model_id = model_id
        self._score = score

    def complete(self, _prompt: str) -> str:
        return f'{{"score": {self._score}, "reason": "stub judge"}}'


class AnthropicClient:
    """Real judge. Needs `pip install anthropic` and ANTHROPIC_API_KEY."""

    def __init__(self, model_id: str = "claude-opus-5"):
        import anthropic

        self.model_id = model_id
        self._client = anthropic.Anthropic()

    def complete(self, prompt: str) -> str:
        output_config: dict[str, Any] = {
            "format": {
                "type": "json_schema",
                "schema": {
                    "type": "object",
                    "properties": {
                        "score": {"type": "number"},
                        "reason": {"type": "string"},
                    },
                    "required": ["score", "reason"],
                    "additionalProperties": False,
                },
            },
        }
        # Haiku doesn't accept the effort parameter at all; only set it for
        # models that support tuning it down for this short, bounded call.
        if "haiku" not in self.model_id:
            output_config["effort"] = "low"

        response = self._client.messages.create(
            model=self.model_id,
            max_tokens=1024,
            output_config=output_config,
            messages=[{"role": "user", "content": prompt}],
        )
        return next(b.text for b in response.content if b.type == "text")
