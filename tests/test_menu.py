import unittest
from types import SimpleNamespace
from unittest.mock import patch

from telegram import KeyboardButton

from antijob_bot.config import config
from antijob_bot.conversations import Conversation
from antijob_bot.menu import Menu
from antijob_bot.menu import MenuItem


class MenuTests(unittest.TestCase):
    def setUp(self):
        self.previous_items = getattr(Menu, "items", None)
        Menu.init(
            [
                MenuItem("Public", callback=lambda *_: None),
                MenuItem(
                    "Admin",
                    callback=lambda *_: None,
                    admin=True,
                ),
                MenuItem(
                    KeyboardButton("Enter"),
                    callback=lambda *_: None,
                    enter=Conversation.FEEDBACK,
                ),
                MenuItem("No callback"),
            ]
        )

    def tearDown(self):
        if self.previous_items is None:
            del Menu.items
        else:
            Menu.items = self.previous_items

    def test_text_returns_button_text_or_string(self):
        self.assertEqual(Menu.items[0][0].text, "Public")
        self.assertEqual(Menu.items[0][2].text, "Enter")

    def test_filters_admin_items_and_builds_handlers(self):
        self.assertEqual(
            [
                [button if isinstance(button, str) else button.text for button in row]
                for row in Menu.keyboard()
            ],
            [["Public", "Enter", "No callback"]],
        )
        self.assertEqual(len(Menu.keyboard(admin=True)[0]), 4)
        self.assertEqual(len(Menu.handlers()), 3)
        self.assertIsNotNone(Menu.items[0][0].handler)
        self.assertIsNone(Menu.items[0][3].handler)

    def test_admin_filter_requires_admin_ids(self):
        with patch.object(config, "get_admin_ids", return_value={10}):
            admin_filter = Menu.items[0][1].filters
        self.assertTrue(admin_filter)

    def test_reply_markup_selects_admin_keyboard_for_admin_update(self):
        user = type("User", (), {"id": 10})()
        update = SimpleNamespace(effective_user=user)
        with patch.object(config, "get_admin_ids", return_value={10}):
            markup = Menu.reply_markup(update, one_time_keyboard=True)
        self.assertTrue(markup.one_time_keyboard)
        self.assertEqual(len(markup.keyboard[0]), 4)
        self.assertTrue(markup.is_persistent)

    def test_reply_markup_defaults_to_public_keyboard(self):
        markup = Menu.reply_markup()
        self.assertEqual(len(markup.keyboard[0]), 3)
        self.assertTrue(markup.resize_keyboard)

    def test_reply_markup_uses_public_keyboard_without_effective_user(self):
        markup = Menu.reply_markup(SimpleNamespace(effective_user=None))
        self.assertEqual(len(markup.keyboard[0]), 3)

    def test_entry_point_handler_finds_matching_conversation(self):
        self.assertIs(
            Menu.entry_point_handler(Conversation.FEEDBACK), Menu.items[0][2].handler
        )

    def test_entry_point_handler_raises_when_conversation_is_missing(self):
        Menu.items[0].append(MenuItem("Broken", enter=Conversation.BROADCAST))
        with self.assertRaisesRegex(Exception, "handler for"):
            Menu.entry_point_handler(Conversation.BROADCAST)
