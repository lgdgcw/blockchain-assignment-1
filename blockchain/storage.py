"""Общий файл блокчейна (JSON): блоки и ожидающие транзакции. Читается перед каждой командой."""
import json
import os


class StorageError(Exception):
    """Файл нельзя прочитать или он имеет неверный формат."""


def read_json(path, missing=None):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        if missing is not None:
            return missing
        raise StorageError("file '" + path + "' not found")
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise StorageError("file '" + path + "' is corrupted: " + str(error))


def load(path):
    data = read_json(path)
    if type(data) is not dict or type(data.get("blocks")) is not list or type(data.get("pending")) is not list:
        raise StorageError("file '" + path + "' has unexpected format")
    return data


def save(path, data):
    """Сначала пишем во временный файл, затем атомарно заменяем основной."""
    temp_path = path + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
    os.replace(temp_path, path)
