"""Try the LLM setup with one tiny, made-up request (no personal data):

    uv run python -m app.llm.smoke                    # LLM_PROVIDERS order, records a cassette
    uv run python -m app.llm.smoke --only ollama      # one provider, no fallback
    uv run python -m app.llm.smoke --mode live        # don't save anything

Prints which provider answered, the checked answer, tokens and seconds. In record mode
the answer is saved in LLM_CASSETTE_DIR; a second run replays it without the network.
"""

import argparse
import logging

from pydantic import BaseModel

from app.config import get_settings
from app.llm.factory import build_client
from app.llm.types import ChatMessage


class Languages(BaseModel):
    languages: list[str]


MESSAGES = [
    ChatMessage(role="system", content="You name programming languages."),
    ChatMessage(role="user", content="Name exactly three programming languages."),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", help="ask just this provider (gemini or ollama)")
    parser.add_argument("--mode", choices=["live", "record", "replay"], default="record")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    settings = get_settings().model_copy(update={"llm_mode": args.mode})
    result = build_client(settings, only=args.only).complete(MESSAGES, Languages)

    print(f"answer: {result.value.languages}")
    for call in result.calls:
        print(
            f"{call.purpose}: {call.provider}/{call.model} from {call.source}, "
            f"{call.seconds:.1f} s, {call.prompt_tokens} + {call.completion_tokens} tokens"
        )
    if args.mode == "record":
        print(f"cassettes in: {settings.llm_cassette_dir}")


if __name__ == "__main__":
    main()
