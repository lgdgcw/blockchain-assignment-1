"""Операции клиента над файлами: новый чейн, аккаунт, транзакция, блок."""
import os

from . import builder, storage, wallet
from .block import create_genesis_block
from .pos import create_block, next_validator
from .rules import check_transaction, filter_pending, is_valid_name
from .transaction import TxError
from .verify import verify_chain

STARTING_VALIDATOR = "George"


def init_chain(path, wallet_path):
    """Создаёт новый чейн с genesis-блоком, если файла ещё нет. True, если создал."""
    if os.path.exists(path):
        return False
    address = wallet.create_key(wallet_path, STARTING_VALIDATOR)
    storage.save(path, {"blocks": [create_genesis_block(address, STARTING_VALIDATOR)], "pending": []})
    return True


def open_valid(path):
    """Читает файл и проверяет цепочку. Возвращает (данные, состояние после блоков)."""
    data = storage.load(path)
    ok, message, state = verify_chain(data["blocks"])
    if not ok:
        raise TxError("the blockchain file is broken -> " + message)
    return data, state


def create_account(path, wallet_path, name):
    data, state = open_valid(path)
    pending_state = filter_pending(state, data["pending"])[0]
    if not is_valid_name(name):
        raise TxError("name: 1-20 symbols, letters/digits/_/- only")
    if pending_state.address_by_name(name) is not None:
        raise TxError("account name '" + name + "' is already taken")
    address = wallet.create_key(wallet_path, name)
    tx = builder.build_faucet(address, name)
    check_transaction(tx, pending_state)
    data["pending"].append(tx)
    storage.save(path, data)
    return address, tx


def submit(path, wallet_path, sender_name, build):
    """build(состояние, отправитель, ключ) -> транзакция. Проверяет и кладёт в очередь."""
    data, state = open_valid(path)
    pending_state = filter_pending(state, data["pending"])[0]
    sender = pending_state.address_by_name(sender_name)
    if sender is None:
        raise TxError("unknown account '" + sender_name + "'")
    key = wallet.private_key(wallet_path, sender)
    if key is None:
        raise TxError("this wallet has no private key of " + sender_name)
    tx = build(pending_state, sender, key)
    check_transaction(tx, pending_state)
    data["pending"].append(tx)
    storage.save(path, data)
    return tx


def add_block(path, wallet_path):
    """Возвращает (блок, отклонённые)."""
    data, state = open_valid(path)
    validator = next_validator(data["blocks"], state)
    key = wallet.private_key(wallet_path, validator)
    if key is None:
        raise TxError("it is the turn of " + state.label(validator) + "; this wallet has no key")
    block, rejected = create_block(data["blocks"], state, data["pending"], key)
    data["blocks"].append(block)
    data["pending"] = []
    storage.save(path, data)
    return block, rejected
