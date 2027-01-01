"""Terminal events must describe committed history and allow the next turn."""
import asyncio
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.conversation import Conversations
from backend.database import Database
from backend.providers import ProviderError
from backend.schemas import Chat


@pytest.mark.parametrize('outcome', ['done', 'error', 'cancelled', 'cancelled_after_delta'])
def test_terminal_event_is_committed_before_client_receives_it(tmp_path, outcome):
    waiting = asyncio.Event()
    closed = asyncio.Event()

    class Provider:
        config = {'id': 'nvidia'}

        async def stream(self, messages, model):
            try:
                yield 'Hola'
                if outcome == 'error':
                    raise ProviderError('quota', 429)
                if outcome == 'cancelled':
                    waiting.set()
                    await asyncio.Event().wait()
            finally:
                closed.set()

    async def run():
        db = Database(tmp_path / 'history.db')
        service = Conversations(db, lambda task: (Provider(), 'test-model'))
        prepared = service.prepare(Chat(message='Hola'))
        events = service.events(prepared)
        assert (await anext(events))['type'] == 'start'
        if outcome == 'cancelled':
            # Cancellation must work while the provider is still producing
            # unvalidated text, before any delta is safe to expose.
            pending = asyncio.create_task(anext(events))
            await asyncio.wait_for(waiting.wait(), timeout=2)
            assert db.history(prepared[1])[-1]['content'] == ''
            assert service.cancel(prepared[0])
            terminal = await asyncio.wait_for(pending, timeout=2)
            assert closed.is_set()
        elif outcome == 'error':
            # A failed draft never passes validation or becomes a delta.
            terminal = await anext(events)
            assert terminal['code'] == 'quota'
        else:
            assert (await anext(events)) == {
                'type': 'delta', 'request_id': prepared[0], 'conversation_id': prepared[1],
                'message_id': prepared[2], 'sequence': 2, 'text': 'Hola',
            }
            if outcome == 'cancelled_after_delta':
                assert service.cancel(prepared[0])
            terminal = await anext(events)
        expected_terminal = 'cancelled' if outcome.startswith('cancelled') else outcome
        assert terminal['type'] == expected_terminal
        expected = 'complete' if outcome == 'done' else expected_terminal
        # The generator is still suspended at yield; its finally has not run.
        assert db.history(prepared[1])[-1]['status'] == expected
        expected_text = 'Hola' if outcome in ('done', 'cancelled_after_delta') else ''
        assert db.history(prepared[1])[-1]['content'] == expected_text
        assert prepared[0] not in service.active
        next_turn = service.prepare(Chat(conversation_id=prepared[1], message='Otra'))
        await events.aclose()
        # Cleaning the old stream must not release the new conversation lock.
        assert prepared[1] in service.by_conversation
        with pytest.raises(ValueError, match='ya está generando'):
            service.prepare(Chat(conversation_id=prepared[1], message='Duplicada'))
        next_events = service.events(next_turn)
        assert (await anext(next_events))['type'] == 'start'
        await next_events.aclose()
        assert not service.active

    asyncio.run(run())
