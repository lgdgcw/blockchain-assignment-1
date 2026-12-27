"""Полная проверка: цепочка воспроизводится с пустого UTXO-набора."""
from . import transaction as t
from .block import GENESIS_PREV_HASH, compute_block_hash, transactions_root
from .pos import select_validator
from .rules import check_transaction
from .state import State
from .transaction import TxError

_FIELD_TYPES = {
    "index": int, "timestamp": int, "prev_hash": str, "merkle_root": str,
    "validator": str, "hash": str, "signature": str, "transactions": list,
}


class _BlockError(Exception):
    pass


def _check_block(blocks, position, state):
    block = blocks[position]
    if not isinstance(block, dict) or set(block) != set(_FIELD_TYPES):
        raise _BlockError("malformed block")
    if any(type(block[name]) is not kind for name, kind in _FIELD_TYPES.items()):
        raise _BlockError("malformed block")
    transactions = block["transactions"]
    if not transactions or not all(t.has_valid_structure(tx) for tx in transactions):
        raise _BlockError("malformed block")

    if block["index"] != position:
        raise _BlockError("wrong block number")
    expected_prev = GENESIS_PREV_HASH if position == 0 else blocks[position - 1]["hash"]
    if block["prev_hash"] != expected_prev:
        raise _BlockError("wrong previous block hash")
    if transactions_root(transactions) != block["merkle_root"]:
        raise _BlockError("wrong Merkle root")
    if compute_block_hash(block) != block["hash"]:
        raise _BlockError("wrong block hash")

    types = [tx["type"] for tx in transactions]
    if position == 0:
        if types != ["genesis"] or block["validator"] or block["signature"]:
            raise _BlockError("wrong genesis block")
    else:
        # ставки берутся из состояния ДО этого блока
        if block["validator"] != select_validator(state.stakes(), block["prev_hash"], position):
            raise _BlockError("wrong validator")
        if types[0] != "reward" or types.count("reward") != 1 or "genesis" in types:
            raise _BlockError("block must have exactly one reward (first) and no genesis")
        reward = transactions[0]
        if reward["note"] != "reward for block " + str(position):
            raise _BlockError("wrong reward note")
        if reward["outputs"] and reward["outputs"][0]["address"] != block["validator"]:
            raise _BlockError("reward does not go to the validator")

    for number, tx in enumerate(transactions, start=1):
        try:
            check_transaction(tx, state)
        except TxError as error:
            raise _BlockError("transaction " + str(number) + ": " + str(error))
        state.apply(tx)

    if position > 0 and not t.verify_signature(block["hash"], block["signature"], block["validator"]):
        raise _BlockError("wrong signature of the validator")

    expected = t.GENESIS_AMOUNT + t.FAUCET_AMOUNT * state.faucets + t.REWARD_AMOUNT * position
    if state.total_coins() != expected:
        raise _BlockError("wrong total of coins: " + str(state.total_coins()) + ", expected " + str(expected))


def verify_chain(blocks):
    """(True, сообщение, состояние) или (False, 'Block N: причина', None) для первой ошибки."""
    if type(blocks) is not list or not blocks:
        return False, "Chain is empty: genesis block is missing", None
    state = State()
    for position in range(len(blocks)):
        try:
            _check_block(blocks, position, state)
        except (_BlockError, TxError) as error:
            return False, "Block " + str(position) + ": " + str(error), None
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            return False, "Block " + str(position) + ": malformed block", None
    return True, "Blockchain is valid", state
