"""Proof of Stake: выбор валидатора и создание блока."""
import signature as signing
from myhash import sha256_hex
from . import transaction as t
from .block import make_block
from .rules import filter_pending


def select_validator(stakes, prev_hash, block_number):
    """stakes: адрес -> заблокированные монеты ДО этого блока. Результат может повторить каждый."""
    total = sum(stakes.values())
    if total <= 0:
        raise ValueError("there are no stakes")
    seed = int(sha256_hex(prev_hash + str(block_number)), 16)
    ticket = seed % total
    running = 0
    for address in sorted(stakes):
        running += stakes[address]
        if running > ticket:
            return address


def next_validator(blocks, state):
    return select_validator(state.stakes(), blocks[-1]["hash"], len(blocks))


def create_block(blocks, state, pending, private_key):
    """Создаёт и подписывает следующий блок. private_key - ключ выбранного валидатора.

    Возвращает (блок, отклонённые транзакции). Цепочку не изменяет.
    """
    validator = next_validator(blocks, state)
    index = len(blocks)
    reward = t.make_tx("reward", [], [t.output(validator, t.REWARD_AMOUNT)],
                       "reward for block " + str(index))   # номер блока делает id уникальным
    _, accepted, rejected = filter_pending(state, pending)
    block = make_block(index, blocks[-1]["hash"], validator, [reward] + accepted)
    block["signature"] = format(signing.sign(block["hash"], private_key), "x")
    return block, rejected
