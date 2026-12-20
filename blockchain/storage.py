"""Общий файл блокчейна (JSON): блоки и ожидающие записи. Читается перед каждой командой."""
import json
import os

from .block import create_genesis_block


class StorageError(Exception):
    """Файл нельзя прочитать или он имеет неверный формат."""


def init_file_if_missing(path):
    """Создаёт новый файл с genesis-блоком, если файла ещё нет. Возвращает True, если создал."""
    if os.path.exists(path):
        return False
    save(path, {"blocks": [create_genesis_block()], "pending": []})
    return True


def load(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        raise StorageError("file '" + path + "' not found")
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise StorageError("file '" + path + "' is corrupted: " + str(error))
    if type(data) is not dict or type(data.get("blocks")) is not list or type(data.get("pending")) is not list:
        raise StorageError("file '" + path + "' has unexpected format")
    return data


def save(path, data):
    """Сначала пишем во временный файл, затем атомарно заменяем основной."""
    temp_path = path + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
    os.replace(temp_path, path)
