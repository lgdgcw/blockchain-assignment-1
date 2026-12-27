"""Файл кошелька: закрытые ключи. Хранится отдельно от блокчейна и не коммитится."""
from asymmetric import generate_keys
from . import storage
from .transaction import make_address


def load(path):
    data = storage.read_json(path, missing={"accounts": []})
    if type(data) is not dict or type(data.get("accounts")) is not list:
        raise storage.StorageError("wallet '" + path + "' has unexpected format")
    return data


def create_key(path, name):
    """Создаёт пару ключей, сохраняет закрытый в кошелёк, возвращает адрес."""
    public, private = generate_keys()
    address = make_address(public)
    data = load(path)
    data["accounts"].append({"name": name, "address": address,
                             "n": format(private[0], "x"), "d": format(private[1], "x")})
    storage.save(path, data)
    return address


def private_key(path, address):
    """Закрытый ключ для адреса или None, если его нет в этом кошельке."""
    for account in load(path)["accounts"]:
        if account.get("address") == address:
            return int(account["n"], 16), int(account["d"], 16)
    return None
