import importlib
import unittest


class ApplicationSetupTests(unittest.TestCase):
    def test_application_registers_start_and_conversation_handlers(self):
        module = importlib.import_module("antijob_bot.__main__")
        handlers = [
            handler
            for group_handlers in module.application.handlers.values()
            for handler in group_handlers
        ]
        self.assertGreaterEqual(len(handlers), 6)
        self.assertIsNotNone(module.feedback_handler)
        self.assertIsNotNone(module.broadcast_handler)
        self.assertIsNotNone(module.continue_feedback_handler)
