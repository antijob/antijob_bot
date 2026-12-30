import os

os.environ.update(
    {
        "DB_HOST": "localhost",
        "DB_PORT": "6379",
        "DB_PASSWORD": "test-password",
        "TOKEN": "123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        "MAIN_URL": "https://example.com",
        "NEWS_URL": "https://example.com/news",
        "FEEDBACK_CHAT_ID": "123456",
        "ADMINS": "1,2",
    }
)
