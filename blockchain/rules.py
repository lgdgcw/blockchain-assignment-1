"""Правила приёма транзакций. Каждый отказ - TxError с понятной причиной."""
from . import transaction as t
from .transaction import TxError


def is_valid_name(name):
    return 0 < len(name) <= 20 and all(ch.isalnum() or ch in "_-" for ch in name)


def check_transaction(tx, state):
    """Проверяет транзакцию против состояния. Ничего не меняет."""
    if not t.has_valid_structure(tx):
        raise TxError("malformed transaction")
    kind = tx["type"]
    if kind not in t.SYSTEM_TYPES and kind not in t.USER_TYPES:
        raise TxError("unknown transaction type")
    if len(tx["note"]) > t.MAX_NOTE:
        raise TxError("note is longer than " + str(t.MAX_NOTE) + " symbols")
    if len(tx["outputs"]) == 0:
        raise TxError("transaction has no outputs")

    # правило 5: суммы только целые и положительные
    for out in tx["outputs"]:
        if type(out["amount"]) is not int:
            raise TxError("amount is not a whole number")
        if out["amount"] <= 0:
            raise TxError("amount must be greater than zero")
        t.parse_address(out["address"])

    if tx["id"] != t.compute_id(tx):
        raise TxError("transaction was changed: id does not match the content")
    if tx["id"] in state.txids:
        raise TxError("transaction with this id already exists")

    if kind in t.SYSTEM_TYPES:
        _check_system(tx, state)
    else:
        _check_user(tx, state)


def _check_system(tx, state):
    kind = tx["type"]
    if tx["inputs"] or tx["sender"]:
        raise TxError(kind + " cannot have inputs or a sender")
    if len(tx["outputs"]) != 1:
        raise TxError(kind + " must have exactly one output")
    out = tx["outputs"][0]
    expected = {"genesis": t.GENESIS_AMOUNT, "faucet": t.FAUCET_AMOUNT, "reward": t.REWARD_AMOUNT}[kind]
    if out["amount"] != expected:
        raise TxError("wrong " + kind + " amount (must be " + str(expected) + ")")
    if out["locked"] != (kind == "genesis"):
        raise TxError("wrong lock flag in " + kind)
    if kind == "reward":
        if out["address"] not in state.names:
            raise TxError("reward receiver is not a registered account")
        return
    if out["address"] in state.names:
        raise TxError("this account already received its starting coins")
    if not is_valid_name(tx["note"]):
        raise TxError("bad account name")
    if state.address_by_name(tx["note"]) is not None:
        raise TxError("account name '" + tx["note"] + "' is already taken")


def _check_user(tx, state):
    kind, sender = tx["type"], tx["sender"]
    if sender not in state.names:
        raise TxError("sender is not a registered account")
    if not tx["inputs"]:
        raise TxError("transaction has no inputs")

    seen = set()
    total_in = 0
    for item in tx["inputs"]:
        key = (item["txid"], item["index"])
        if key in seen:                                   # правило 2
            raise TxError("the same output is used twice")
        seen.add(key)
        spent = state.utxo.get(key)
        if spent is None:                                 # правило 1
            raise TxError("input does not exist or is already spent (double spend)")
        if spent["address"] != sender:                    # правило 3
            raise TxError("input does not belong to the sender")
        if kind == "unstake" and not spent["locked"]:
            raise TxError("unstake can spend only locked outputs")
        if kind != "unstake" and spent["locked"]:         # правило 7
            raise TxError("locked coins cannot be spent by " + kind)
        total_in += spent["amount"]

    message = t.body_text(tx)                             # правило 4
    for item in tx["inputs"]:
        if not t.verify_signature(message, item["signature"], sender):
            raise TxError("wrong signature")

    total_out = sum(out["amount"] for out in tx["outputs"])
    if total_in != total_out:                             # правило 6
        raise TxError("sum of inputs (" + str(total_in) + ") is not equal to sum of outputs (" + str(total_out) + ")")

    for out in tx["outputs"]:
        if out["address"] not in state.names:
            raise TxError("receiver is not a registered account")
        if kind != "transfer" and out["address"] != sender:
            raise TxError(kind + " outputs must belong to the sender")
        if kind != "stake" and out["locked"]:
            raise TxError(kind + " cannot create locked outputs")
    if kind == "stake" and not any(out["locked"] for out in tx["outputs"]):
        raise TxError("stake must create a locked output")

    if kind == "unstake":                                 # правило 8
        locked_total = sum(state.stakes().values())
        if locked_total - total_in <= 0:
            raise TxError("unstake would leave no locked coins: nobody could create the next block")


def filter_pending(state, pending):
    """Применяет ожидающие транзакции по очереди.

    Возвращает (состояние после них, принятые, [(отклонённая, причина)]).
    """
    state = state.copy()
    accepted, rejected = [], []
    for tx in pending:
        try:
            if not isinstance(tx, dict) or tx.get("type") in ("genesis", "reward"):
                raise TxError("this type is created only by the program in a block")
            check_transaction(tx, state)
        except TxError as error:
            rejected.append((tx, str(error)))
            continue
        state.apply(tx)
        accepted.append(tx)
    return state, accepted, rejected
