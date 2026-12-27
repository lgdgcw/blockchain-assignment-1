"""Транзакции: структура, id, подпись, адреса.

sender  - адрес отправителя (пусто у genesis, faucet, reward)
inputs  - [{"txid", "index", "signature"}]
outputs - [{"address", "amount", "locked"}]
"""
import json
import time

import signature as signing
from myhash import sha256_hex

GENESIS_AMOUNT = 50
FAUCET_AMOUNT = 100
REWARD_AMOUNT = 10
MAX_NOTE = 100

SYSTEM_TYPES = ("genesis", "faucet", "reward")
USER_TYPES = ("transfer", "stake", "unstake")


class TxError(Exception):
    """Причина, по которой транзакция отклонена."""


# ---------- адреса: открытый ключ в виде текста "n:e" (hex) ----------

def make_address(public_key):
    n, e = public_key
    return format(n, "x") + ":" + format(e, "x")


def parse_address(address):
    try:
        n_text, e_text = address.split(":")
        n, e = int(n_text, 16), int(e_text, 16)
    except (ValueError, AttributeError):
        raise TxError("bad address")
    if n < 2 or e < 2:
        raise TxError("bad address")
    return n, e


def short_address(address):
    n_text = address.split(":")[0]
    return n_text[:4] + "..." + n_text[-4:]


# ---------- сериализация, id, подпись ----------

def canonical(value):
    """Однозначный текст для хеширования: ключи отсортированы, без лишних пробелов."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def body_text(tx):
    """Все поля, кроме id и подписей. Это и хешируется в id, и подписывается."""
    return canonical({
        "type": tx["type"],
        "sender": tx["sender"],
        "inputs": [{"txid": i["txid"], "index": i["index"]} for i in tx["inputs"]],
        "outputs": tx["outputs"],
        "note": tx["note"],
        "timestamp": tx["timestamp"],
    })


def compute_id(tx):
    return sha256_hex(body_text(tx))


def serialize(tx):
    """Лист дерева Меркла: транзакция целиком, вместе с подписями."""
    return canonical(tx)


def output(address, amount, locked=False):
    return {"address": address, "amount": amount, "locked": locked}


def make_tx(tx_type, inputs, outputs, note="", sender="", timestamp=None):
    """inputs - список пар (txid, номер выхода). Подписи добавляет sign_tx."""
    tx = {
        "type": tx_type,
        "sender": sender,
        "inputs": [{"txid": txid, "index": index, "signature": ""} for txid, index in inputs],
        "outputs": outputs,
        "note": note,
        "timestamp": int(time.time()) if timestamp is None else timestamp,
    }
    tx["id"] = compute_id(tx)
    return tx


def sign_tx(tx, private_key):
    value = format(signing.sign(body_text(tx), private_key), "x")
    for item in tx["inputs"]:
        item["signature"] = value
    return tx


def verify_signature(message, signature_hex, address):
    try:
        value = int(signature_hex, 16)
    except (ValueError, TypeError):
        return False
    return signing.verify(message, value, parse_address(address))


def has_valid_structure(tx):
    """Все поля на месте и нужного типа (иначе транзакцию испортили вручную)."""
    if not isinstance(tx, dict):
        return False
    types = {"id": str, "type": str, "sender": str, "inputs": list, "outputs": list,
             "note": str, "timestamp": int}
    if set(tx) != set(types) or any(type(tx[name]) is not kind for name, kind in types.items()):
        return False
    for item in tx["inputs"]:
        if not isinstance(item, dict) or set(item) != {"txid", "index", "signature"}:
            return False
        if type(item["txid"]) is not str or type(item["index"]) is not int or type(item["signature"]) is not str:
            return False
    for item in tx["outputs"]:
        if not isinstance(item, dict) or set(item) != {"address", "amount", "locked"}:
            return False
        if type(item["address"]) is not str or type(item["locked"]) is not bool:
            return False
    return True
