import asyncio

import pytest

from providers.fake import NullAsr


def test_null_asr_refuses_transcribe():
    async def scenario() -> None:
        with pytest.raises(RuntimeError, match="去掉 ASR"):
            await NullAsr().transcribe(b"\x00\x00")

    asyncio.run(scenario())
