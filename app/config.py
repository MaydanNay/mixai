# Начало для реализации многопользовательской архитектуры 1 уровня
_bot_id = None

def set_bot_id(new_id):
    global _bot_id
    _bot_id = new_id

def get_bot_id():
    return _bot_id