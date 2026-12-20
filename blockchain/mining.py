"""Майнинг с простым Proof of Work: хеш блока должен начинаться с '00'."""
import time

from .block import DIFFICULTY_PREFIX, REWARD_AMOUNT, hash_header
from .merkle import merkle_root


def reward_record(miner):
    return "reward -> " + miner + ": " + str(REWARD_AMOUNT)


def mine_block(blocks, pending, miner):
    """Создаёт следующий блок из ожидающих записей. Возвращает готовый блок (в файл не пишет)."""
    previous = blocks[-1]
    records = [reward_record(miner)] + list(pending)   # запись о награде всегда первая
    root = merkle_root(records)
    index = previous["index"] + 1
    timestamp = int(time.time())

    nonce = 0
    while True:
        block_hash = hash_header(index, timestamp, previous["hash"], root, miner, nonce)
        if block_hash.startswith(DIFFICULTY_PREFIX):
            break
        nonce += 1

    return {
        "index": index,
        "timestamp": timestamp,
        "prev_hash": previous["hash"],
        "merkle_root": root,
        "miner": miner,
        "nonce": nonce,
        "hash": block_hash,
        "records": records,
    }
