"""
Cấu hình model Gemini dùng chung cho toàn pipeline.

EMBED_MODEL: phải giống nhau cho cả chunk lẫn câu hỏi, nếu không vector không
cùng không gian và kết quả retrieve sẽ vô nghĩa.

CHAT_MODEL: model sinh văn bản (ví dụ gemini-2.5-flash); đổi trong file này nếu cần.
"""

EMBED_MODEL = "gemini-embedding-001"
CHAT_MODEL = "gemini-2.5-flash"
