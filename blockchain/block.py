"""Структура блока, его хеш и genesis-блок.

Заголовок: index, timestamp, prev_hash, merkle_root, validator; затем hash и signature.
Подпись не входит в хеш. Тело блока - transactions.
"""
import time

from myhash import sha256_hex
from . import transaction as t
from .merkle import merkle_root

GENESIS_PREV_HASH = "0" * 64


def transactions_root(transactions):
    """Корень Меркла по транзакциям (дерево из Assignment 1)."""
    return merkle_root([t.serialize(tx) for tx in transactions])


def compute_block_hash(block):
    fields = ["index", "timestamp", "prev_hash", "merkle_root", "validator"]
    return sha256_hex("|".join(str(block[name]) for name in fields))


def make_block(index, prev_hash, validator, transactions, timestamp=None):
    block = {
        "index": index,
        "timestamp": int(time.time()) if timestamp is None else timestamp,
        "prev_hash": prev_hash,
        "merkle_root": transactions_root(transactions),
        "validator": validator,
        "signature": "",
        "transactions": transactions,
    }
    block["hash"] = compute_block_hash(block)
    return block


def create_genesis_block(address, name):
    """Один genesis: стартовый валидатор получает 50 заблокированных монет. Подписи нет."""
    tx = t.make_tx("genesis", [], [t.output(address, t.GENESIS_AMOUNT, locked=True)], name)
    return make_block(0, GENESIS_PREV_HASH, "", [tx])
