"""Структура блока и вычисление его хеша.

Блок хранится как словарь (удобно сохранять в JSON):
    index, timestamp, prev_hash, merkle_root, miner, nonce  - заголовок
    hash                                                    - хеш заголовка
    records                                                 - тело блока (список записей)
"""
import time

from myhash import sha256_hex
from .merkle import merkle_root

GENESIS_PREV_HASH = "0" * 64
GENESIS_MINER = "genesis"
GENESIS_MESSAGE = "Genesis block: Blockchain Technologies 1, Assignment 1"
DIFFICULTY_PREFIX = "00"
REWARD_AMOUNT = 50


def header_text(index, timestamp, prev_hash, root, miner, nonce):
    """Каноническая строка заголовка: поля через '|'. Хеш блока = хеш этой строки."""
    return "|".join([str(index), str(timestamp), prev_hash, root, miner, str(nonce)])


def hash_header(index, timestamp, prev_hash, root, miner, nonce):
    return sha256_hex(header_text(index, timestamp, prev_hash, root, miner, nonce))


def compute_block_hash(block):
    """Пересчитывает хеш блока по его заголовку."""
    return hash_header(
        block["index"], block["timestamp"], block["prev_hash"],
        block["merkle_root"], block["miner"], block["nonce"],
    )


def create_genesis_block(message=GENESIS_MESSAGE):
    """Первый блок: нет предыдущего блока, единственная запись - короткое сообщение."""
    records = [message]
    block = {
        "index": 0,
        "timestamp": int(time.time()),
        "prev_hash": GENESIS_PREV_HASH,
        "merkle_root": merkle_root(records),
        "miner": GENESIS_MINER,
        "nonce": 0,
        "records": records,
    }
    block["hash"] = compute_block_hash(block)
    return block
