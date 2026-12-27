import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from unittest.mock import patch

from telegram.ext import ConversationHandler

from antijob_bot import conversations
from antijob_bot.callbacks import broadcast
from antijob_bot.callbacks import feedback
from antijob_bot.callbacks import start
from antijob_bot.callbacks import statistics


def message(**kwargs):
    defaults = {
        "id": 10,
        "message_id": 10,
        "chat": SimpleNamespace(id=20),
        "from_user": SimpleNamespace(id=30),
        "reply_to_message": None,
        "reply_text": AsyncMock(),
        "forward": AsyncMock(
            return_value=SimpleNamespace(chat=SimpleNamespace(id=40), id=50)
        ),
        "copy": AsyncMock(return_value=SimpleNamespace(message_id=60)),
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def update(msg=None, callback_query=None, user=None):
    return SimpleNamespace(
        message=msg,
        callback_query=callback_query,
        effective_user=user,
    )


def context(bot=None):
    return SimpleNamespace(bot=bot or SimpleNamespace(id=999))


class CallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_registers_user_and_shows_menu(self):
        msg = message()
        with (
            patch(
                "antijob_bot.callbacks.start.UserStore.add", new_callable=AsyncMock
            ) as add,
            patch("antijob_bot.callbacks.start.Menu.reply_markup", return_value="menu"),
        ):
            result = await start.start(update(msg), context())
        add.assert_awaited_once_with(30)
        msg.reply_text.assert_awaited_once_with(
            "Нажмите на кнопку в меню.", reply_markup="menu"
        )
        self.assertEqual(result, ConversationHandler.END)

    async def test_statistics_displays_user_count(self):
        msg = message()
        with (
            patch(
                "antijob_bot.callbacks.statistics.UserStore.count",
                new_callable=AsyncMock,
                return_value=8,
            ),
            patch(
                "antijob_bot.callbacks.statistics.Menu.reply_markup",
                return_value="menu",
            ),
        ):
            await statistics.show_statistics(update(msg), context())
        msg.reply_text.assert_awaited_once_with(
            "Количество пользователей: 8.", reply_markup="menu"
        )

    async def test_broadcast_tracks_success_and_continues_after_send_failure(self):
        msg = message()
        store = SimpleNamespace(
            ids=AsyncMock(return_value={"11", "12"}),
            add=AsyncMock(),
            count=AsyncMock(return_value=1),
        )
        bot = SimpleNamespace(
            copy_message=AsyncMock(side_effect=[None, RuntimeError("failed")])
        )
        with (
            patch("antijob_bot.callbacks.broadcast.BroadcastStore", return_value=store),
            patch(
                "antijob_bot.callbacks.broadcast.UserStore.count",
                new_callable=AsyncMock,
                return_value=2,
            ),
            patch("antijob_bot.callbacks.broadcast.logger") as logger,
        ):
            await broadcast.broadcast(msg, bot)
        self.assertEqual(bot.copy_message.await_count, 2)
        self.assertEqual(store.add.await_count, 1)
        logger.error.assert_called_once()
        msg.reply_text.assert_awaited_once_with(
            "Рассылка завершена. Отправлено сообщений: 1 из 2."
        )

    async def test_enter_broadcast_reuses_replied_message(self):
        source = message(id=15)
        msg = message(reply_to_message=source)
        with patch(
            "antijob_bot.callbacks.broadcast.broadcast", new_callable=AsyncMock
        ) as send:
            result = await broadcast.enter_broadcast(update(msg), context())
        msg.reply_text.assert_awaited_once_with("Рассылка продолжается.")
        send.assert_awaited_once_with(source, context().bot)
        self.assertEqual(result, ConversationHandler.END)

    async def test_enter_broadcast_prompts_for_new_message(self):
        msg = message()
        result = await broadcast.enter_broadcast(update(msg), context())
        self.assertEqual(result, conversations.Conversation.EXPECT_MESSAGE)
        msg.reply_text.assert_awaited_once()

    async def test_send_broadcast_sends_current_message(self):
        msg = message()
        with patch(
            "antijob_bot.callbacks.broadcast.broadcast", new_callable=AsyncMock
        ) as send:
            result = await broadcast.send_broadcast(update(msg), context())
        msg.reply_text.assert_awaited_once_with("Рассылка начинается.")
        send.assert_awaited_once_with(msg, context().bot)
        self.assertEqual(result, ConversationHandler.END)

    async def test_cancel_broadcast_answers_and_notifies_user(self):
        query = SimpleNamespace(answer=AsyncMock(), from_user=SimpleNamespace(id=30))
        bot = SimpleNamespace(send_message=AsyncMock())
        with patch(
            "antijob_bot.callbacks.broadcast.Menu.reply_markup", return_value="menu"
        ):
            result = await broadcast.cancel_broadcast(
                update(callback_query=query), context(bot)
            )
        query.answer.assert_awaited_once()
        bot.send_message.assert_awaited_once_with(
            30, "Рассылка отменена.", reply_markup="menu"
        )
        self.assertEqual(result, ConversationHandler.END)

    async def test_send_link_skips_update_without_message(self):
        await feedback.send_link(update(), "text", "button", "https://example.com")

    async def test_send_link_sends_button_markup(self):
        msg = message()
        await feedback.send_link(
            update(msg), "Link text", "Open", "https://example.com"
        )
        msg.reply_text.assert_awaited_once()
        args, kwargs = msg.reply_text.await_args
        self.assertEqual(args, ("Link text",))
        self.assertEqual(
            kwargs["reply_markup"].inline_keyboard[0][0].url, "https://example.com"
        )

    async def test_set_feedback_value_saves_original_message_reference(self):
        fake_client = SimpleNamespace(set=AsyncMock())
        with patch("antijob_bot.callbacks.feedback.client", fake_client):
            await feedback.set_feedback_value(
                40,
                50,
                SimpleNamespace(chat=SimpleNamespace(id=20), id=10),
            )
        fake_client.set.assert_awaited_once_with("feedback:40:50", "20 10")

    async def test_feedback_links_and_entry_point(self):
        msg = message()
        feedback_update = update(msg)
        result = await feedback.enter_feedback(feedback_update, context())
        self.assertEqual(result, conversations.Conversation.EXPECT_MESSAGE)
        msg.reply_text.assert_awaited_once()

        with patch(
            "antijob_bot.callbacks.feedback.send_link", new_callable=AsyncMock
        ) as send:
            self.assertEqual(
                await feedback.follow_reviews_bot(feedback_update, context()),
                ConversationHandler.END,
            )
            self.assertEqual(
                await feedback.follow_support(feedback_update, context()),
                ConversationHandler.END,
            )
        self.assertEqual(send.await_count, 2)
        self.assertEqual(feedback.feedback_key(1, 2), "feedback:1:2")

    async def test_send_feedback_forwards_and_saves_reply_mapping(self):
        msg = message()
        msg.forward = AsyncMock(
            return_value=SimpleNamespace(chat=SimpleNamespace(id=40), id=50)
        )
        with patch(
            "antijob_bot.callbacks.feedback.set_feedback_value", new_callable=AsyncMock
        ) as save:
            result = await feedback.send_feedback(update(msg), context())
        msg.forward.assert_awaited_once_with("123456")
        save.assert_awaited_once_with(40, 50, msg)
        msg.reply_text.assert_awaited_once_with("Сообщение отправлено.")
        self.assertEqual(result, ConversationHandler.END)

    async def test_cancel_feedback_answers_and_notifies_user(self):
        query = SimpleNamespace(answer=AsyncMock(), from_user=SimpleNamespace(id=30))
        bot = SimpleNamespace(send_message=AsyncMock())
        with patch(
            "antijob_bot.callbacks.feedback.Menu.reply_markup", return_value="menu"
        ):
            result = await feedback.cancel_feedback(
                update(callback_query=query), context(bot)
            )
        query.answer.assert_awaited_once()
        bot.send_message.assert_awaited_once_with(
            30, "Отправка отменена.", reply_markup="menu"
        )
        self.assertEqual(result, ConversationHandler.END)

    async def test_continue_feedback_falls_back_for_non_bot_reply(self):
        msg = message(
            reply_to_message=SimpleNamespace(
                from_user=SimpleNamespace(id=100), chat=SimpleNamespace(id=20), id=5
            )
        )
        with patch(
            "antijob_bot.callbacks.feedback.start",
            new_callable=AsyncMock,
            return_value=7,
        ) as fallback:
            result = await feedback.continue_feedback(update(msg), context())
        fallback.assert_awaited_once()
        self.assertEqual(result, 7)

    async def test_continue_feedback_falls_back_without_mapping(self):
        msg = message(
            reply_to_message=SimpleNamespace(
                from_user=SimpleNamespace(id=999), chat=SimpleNamespace(id=20), id=5
            )
        )
        with (
            patch(
                "antijob_bot.callbacks.feedback.client.get",
                new_callable=AsyncMock,
                return_value=None,
            ),
            patch(
                "antijob_bot.callbacks.feedback.start",
                new_callable=AsyncMock,
                return_value=7,
            ) as fallback,
        ):
            self.assertEqual(
                await feedback.continue_feedback(update(msg), context()), 7
            )
        fallback.assert_awaited_once()

    async def test_continue_feedback_copies_reply_and_stores_mapping(self):
        msg = message(
            reply_to_message=SimpleNamespace(
                from_user=SimpleNamespace(id=999), chat=SimpleNamespace(id=20), id=5
            )
        )
        msg.copy = AsyncMock(return_value=SimpleNamespace(message_id=60))
        fake_client = SimpleNamespace(get=AsyncMock(return_value="40 50"))
        with (
            patch("antijob_bot.callbacks.feedback.client", fake_client),
            patch(
                "antijob_bot.callbacks.feedback.set_feedback_value",
                new_callable=AsyncMock,
            ) as save,
        ):
            await feedback.continue_feedback(update(msg), context())
        msg.copy.assert_awaited_once_with("40", reply_to_message_id="50")
        save.assert_awaited_once_with("40", 60, msg)
        msg.reply_text.assert_awaited_once_with("Ответ отправлен.")
