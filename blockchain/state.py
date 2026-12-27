"""UTXO-набор и список аккаунтов. Балансы нигде не хранятся, а считаются по выходам."""
from .transaction import short_address


class State:
    def __init__(self):
        self.utxo = {}       # (txid, номер) -> выход
        self.names = {}      # адрес -> имя; сюда же входят все зарегистрированные аккаунты
        self.txids = set()   # id всех уже применённых транзакций
        self.faucets = 0

    def copy(self):
        other = State()
        other.utxo = dict(self.utxo)
        other.names = dict(self.names)
        other.txids = set(self.txids)
        other.faucets = self.faucets
        return other

    def apply(self, tx):
        """Применяет уже проверенную транзакцию."""
        for item in tx["inputs"]:
            self.utxo.pop((item["txid"], item["index"]), None)
        for number, out in enumerate(tx["outputs"]):
            self.utxo[(tx["id"], number)] = out
        if tx["type"] in ("genesis", "faucet"):
            self.names[tx["outputs"][0]["address"]] = tx["note"]
        if tx["type"] == "faucet":
            self.faucets += 1
        self.txids.add(tx["id"])

    def outputs_of(self, address, locked):
        """Неизрасходованные выходы адреса: список (ключ, выход)."""
        return [(key, out) for key, out in self.utxo.items()
                if out["address"] == address and out["locked"] == locked]

    def balance(self, address):
        """(доступно, заблокировано)."""
        available = sum(out["amount"] for _, out in self.outputs_of(address, False))
        locked = sum(out["amount"] for _, out in self.outputs_of(address, True))
        return available, locked

    def stakes(self):
        result = {}
        for out in self.utxo.values():
            if out["locked"]:
                result[out["address"]] = result.get(out["address"], 0) + out["amount"]
        return result

    def total_coins(self):
        return sum(out["amount"] for out in self.utxo.values())

    def address_by_name(self, name):
        for address, known in self.names.items():
            if known.lower() == name.lower():
                return address
        return None

    def label(self, address):
        return self.names.get(address, "?") + " (" + short_address(address) + ")"


def replay(blocks):
    """Состояние после всех блоков без проверок (для просмотра)."""
    state = State()
    for block in blocks:
        for tx in block["transactions"]:
            state.apply(tx)
    return state
