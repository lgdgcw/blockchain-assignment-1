"""Сборка транзакций из UTXO отправителя. Проверка выполняется отдельно в rules.py."""
from . import transaction as t
from .transaction import TxError


def _check_amount(amount):
    if type(amount) is not int:
        raise TxError("amount is not a whole number")
    if amount <= 0:
        raise TxError("amount must be greater than zero")


def _select(state, sender, amount):
    """Берёт свободные выходы, пока не наберётся нужная сумма. Возвращает (входы, сдача)."""
    chosen, total = [], 0
    for key, out in state.outputs_of(sender, False):
        chosen.append(key)
        total += out["amount"]
        if total >= amount:
            return chosen, total - amount
    available, locked = state.balance(sender)
    raise TxError("not enough coins: available " + str(available) + ", needed " + str(amount)
                  + " (locked " + str(locked) + " cannot be spent)")


def build_transfer(state, sender, private_key, receiver, amount, note=""):
    _check_amount(amount)
    inputs, change = _select(state, sender, amount)
    outputs = [t.output(receiver, amount)]
    if change > 0:
        outputs.append(t.output(sender, change))
    return t.sign_tx(t.make_tx("transfer", inputs, outputs, note, sender), private_key)


def build_stake(state, sender, private_key, amount, note=""):
    _check_amount(amount)
    inputs, change = _select(state, sender, amount)
    outputs = [t.output(sender, amount, locked=True)]
    if change > 0:
        outputs.append(t.output(sender, change))
    return t.sign_tx(t.make_tx("stake", inputs, outputs, note, sender), private_key)


def build_unstake(state, sender, private_key, keys, note=""):
    """keys - какие заблокированные выходы разблокировать (целиком)."""
    total = 0
    for key in keys:
        out = state.utxo.get(key)
        if out is None:
            raise TxError("input does not exist or is already spent")
        total += out["amount"]
    _check_amount(total)
    outputs = [t.output(sender, total)]
    return t.sign_tx(t.make_tx("unstake", keys, outputs, note, sender), private_key)


def build_faucet(address, name):
    return t.make_tx("faucet", [], [t.output(address, t.FAUCET_AMOUNT)], name)
