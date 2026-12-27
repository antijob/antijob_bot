import unittest
from unittest.mock import AsyncMock
from unittest.mock import patch

from antijob_bot import database


class DatabaseTests(unittest.IsolatedAsyncioTestCase):
    async def test_persistence_loads_conversations_from_redis(self):
        persistence = database.RedisPersistence()
        fake_client = AsyncMock()
        fake_client.get.return_value = "{}"
        with patch.object(database, "client", fake_client):
            conversations = await persistence.get_conversations("feedback")
        self.assertEqual(conversations, {})
        fake_client.get.assert_awaited_once_with("conversations")

    async def test_persistence_initializes_empty_conversations_when_missing(self):
        persistence = database.RedisPersistence()
        fake_client = AsyncMock()
        fake_client.get.return_value = None
        with patch.object(database, "client", fake_client):
            self.assertEqual(await persistence.get_conversations("feedback"), {})
        fake_client.get.assert_awaited_once_with("conversations")

    async def test_update_conversation_flushes_persistence(self):
        persistence = database.RedisPersistence()
        fake_client = AsyncMock()
        with patch.object(database, "client", fake_client):
            await persistence.update_conversation("feedback", (1, 2, 3), 4)
        fake_client.set.assert_awaited_once_with(
            "conversations", persistence.conversations_json
        )

    async def test_flush_skips_empty_persistence(self):
        persistence = database.RedisPersistence()
        fake_client = AsyncMock()
        with patch.object(database, "client", fake_client):
            await persistence.flush()
        fake_client.set.assert_not_awaited()

    async def test_user_store_uses_shared_user_set(self):
        fake_client = AsyncMock()
        fake_client.sadd.return_value = 1
        fake_client.scard.return_value = 3
        with patch.object(database, "client", fake_client):
            self.assertEqual(await database.UserStore.add(7), 1)
            self.assertEqual(await database.UserStore.count(), 3)
        fake_client.sadd.assert_awaited_once_with("users", 7)
        fake_client.scard.assert_awaited_once_with("users")

    async def test_broadcast_store_tracks_delivery_and_remaining_users(self):
        fake_client = AsyncMock()
        fake_client.sadd.return_value = 1
        fake_client.scard.return_value = 2
        fake_client.sdiff.return_value = {"2", "3"}
        store = database.BroadcastStore(99)
        with patch.object(database, "client", fake_client):
            self.assertEqual(await store.add(1), 1)
            self.assertEqual(await store.count(), 2)
            self.assertEqual(await store.ids(), {"2", "3"})
        self.assertEqual(store.KEY, "broadcast:99")
        fake_client.sadd.assert_awaited_once_with("broadcast:99", 1)
        fake_client.scard.assert_awaited_once_with("broadcast:99")
        fake_client.sdiff.assert_awaited_once_with("users", "broadcast:99")
