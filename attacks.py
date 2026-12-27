"""Четыре атаки на КОПИЯХ файла блокчейна. Оригинал не изменяется.
Запуск:  python attacks.py [файл_чейна] [файл_кошелька]
Нужен чейн хотя бы с одним переводом в блоке и двумя аккаунтами в кошельке.
"""
import copy
import os
import sys

import signature as signing
from blockchain import storage, wallet
from blockchain.block import compute_block_hash, transactions_root
from blockchain.transaction import compute_id
from blockchain.verify import verify_chain


def reseal(block):
    """Злоумышленник пересчитывает корень Меркла и хеш (но не может подделать подписи)."""
    block["merkle_root"] = transactions_root(block["transactions"])
    block["hash"] = compute_block_hash(block)


def find_transfer(blocks):
    for number, block in enumerate(blocks):
        for position, tx in enumerate(block["transactions"]):
            if tx["type"] == "transfer":
                return number, position
    return None


def changed_amount(data, number, position, wallet_path):
    tx = data["blocks"][number]["transactions"][position]
    tx["outputs"][0]["amount"] += 1000
    tx["id"] = compute_id(tx)
    reseal(data["blocks"][number])


def double_spend(data, number, position, wallet_path):
    block = data["blocks"][number]
    block["transactions"].append(copy.deepcopy(block["transactions"][position]))
    # копия с другой заметкой и новым id, которая тратит тот же выход
    block["transactions"][-1]["note"] = "again"
    block["transactions"][-1]["id"] = compute_id(block["transactions"][-1])
    reseal(block)


def forged_signature(data, number, position, wallet_path):
    for item in data["blocks"][number]["transactions"][position]["inputs"]:
        item["signature"] = format(int(item["signature"], 16) + 1, "x")
    reseal(data["blocks"][number])


def wrong_validator(data, number, position, wallet_path):
    block = data["blocks"][number]
    for account in wallet.load(wallet_path)["accounts"]:
        if account["address"] != block["validator"]:
            block["validator"] = account["address"]
            reward = block["transactions"][0]
            reward["outputs"][0]["address"] = account["address"]
            reward["id"] = compute_id(reward)
            reseal(block)
            key = wallet.private_key(wallet_path, account["address"])
            block["signature"] = format(signing.sign(block["hash"], key), "x")
            return
    raise SystemExit("The wallet has no second account for this attack.")


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "pos_chain.json"
    wallet_path = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(path)[0] + ".wallet.json"
    try:
        original = storage.load(path)
    except storage.StorageError as error:
        raise SystemExit(str(error))
    ok, message, _ = verify_chain(original["blocks"])
    print("Original " + path + ": " + message)
    if not ok:
        return
    target = find_transfer(original["blocks"])
    if target is None:
        raise SystemExit("Make at least one transfer and create a block first.")
    for name, attack in (("changed_amount", changed_amount), ("double_spend", double_spend),
                         ("forged_signature", forged_signature), ("wrong_validator", wrong_validator)):
        data = copy.deepcopy(original)
        attack(data, target[0], target[1], wallet_path)
        copy_path = "attack_" + name + ".json"
        storage.save(copy_path, data)
        print("Attack " + name.ljust(17) + "(" + copy_path + ") -> " + verify_chain(data["blocks"])[1])
    print("View: own work")


if __name__ == "__main__":
    main()
