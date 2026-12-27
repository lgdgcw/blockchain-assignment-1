"""Консольный клиент учебного блокчейна.
Запуск:  python main.py [файл_чейна] [файл_кошелька]
"""
import os
import sys
import time

from blockchain import builder, service, storage
from blockchain.merkle import merkle_proof, proof_steps, verify_proof
from blockchain.state import replay
from blockchain.transaction import TxError, serialize, short_address
from blockchain.rules import filter_pending
from blockchain.verify import verify_chain
from myhash import sha256_hex

AUTHOR = "Aruzhan Khamitova"
VIEW_BY = "own work"
DEFAULT_FILE = "pos_chain.json"


def footer():
    print("View: " + VIEW_BY)


def ask(prompt):
    return input(prompt).strip()


def ask_amount(prompt):
    text = ask(prompt)
    try:
        return int(text)
    except ValueError:
        raise TxError("amount is not a whole number")


def ask_number(prompt, limit):
    """Номер от 0 до limit-1 или None."""
    text = ask(prompt)
    if not text.isdecimal() or int(text) >= limit:
        return None
    return int(text)


def when(timestamp):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(timestamp))


def views(path):
    """Данные для просмотра: (файл, состояние после блоков, состояние с ожидающими)."""
    data = storage.load(path)
    state = replay(data["blocks"])
    return data, state, filter_pending(state, data["pending"])[0]


def print_tx(tx, names, outputs_by_key, indent="    "):
    print(indent + "id     : " + tx["id"])
    print(indent + "type   : " + tx["type"] + "   time: " + when(tx["timestamp"]))
    if tx["sender"]:
        print(indent + "sender : " + names.label(tx["sender"]))
    for item in tx["inputs"]:
        spent = outputs_by_key.get((item["txid"], item["index"]))
        amount = "?" if spent is None else str(spent["amount"])
        print(indent + "input  : " + item["txid"][:16] + "...#" + str(item["index"]) + "  (" + amount + ")")
    for number, out in enumerate(tx["outputs"]):
        lock = "  [locked]" if out["locked"] else ""
        print(indent + "output : #" + str(number) + "  " + str(out["amount"]) + " -> "
              + names.label(out["address"]) + lock)
    if tx["note"]:
        print(indent + "note   : " + tx["note"])
    if tx["inputs"]:
        print(indent + "signature: " + tx["inputs"][0]["signature"][:32] + "...")


def all_transactions(data):
    """(номер блока или None для ожидающих, транзакция)."""
    for block in data["blocks"]:
        for tx in block["transactions"]:
            yield block["index"], tx
    for tx in data["pending"]:
        yield None, tx


def all_outputs(data):
    return {(tx["id"], n): out for _, tx in all_transactions(data) for n, out in enumerate(tx["outputs"])}


# ---------- команды ----------

def cmd_create_account(path, wallet_path):
    address, tx = service.create_account(path, wallet_path, ask("Account name: "))
    print("Account created: " + tx["note"] + " (" + short_address(address) + ")")
    print("Faucet transaction is waiting: +100. Create a block to confirm it.")


def cmd_accounts(path):
    data, state, pending = views(path)
    print("  " + "Account".ljust(36) + "Available".rjust(10) + "Locked".rjust(8))
    for address in state.names:
        available, locked = state.balance(address)
        print("  " + state.label(address).ljust(36) + str(available).rjust(10) + str(locked).rjust(8))
    waiting = [pending.label(a) for a in pending.names if a not in state.names]
    if waiting:
        print("Waiting for a block: " + ", ".join(waiting))
    print("Total coins: " + str(state.total_coins()))


def queued(tx):
    print("Transaction accepted to the waiting list.")
    print("id: " + tx["id"])


def cmd_send(path, wallet_path):
    sender = ask("From (name): ")
    receiver_name = ask("To (name): ")
    amount = ask_amount("Amount: ")
    note = ask("Note (optional): ")

    def build(state, address, key):
        receiver = state.address_by_name(receiver_name)
        if receiver is None:
            raise TxError("unknown account '" + receiver_name + "'")
        return builder.build_transfer(state, address, key, receiver, amount, note)

    queued(service.submit(path, wallet_path, sender, build))


def cmd_stake(path, wallet_path):
    sender = ask("Account (name): ")
    amount = ask_amount("Amount to lock: ")
    queued(service.submit(path, wallet_path, sender,
                          lambda state, address, key: builder.build_stake(state, address, key, amount)))


def cmd_unstake(path, wallet_path):
    sender = ask("Account (name): ")

    def build(state, address, key):
        locked = state.outputs_of(address, True)
        if not locked:
            raise TxError("this account has no locked coins")
        for number, (_, out) in enumerate(locked):
            print("  " + str(number) + ". " + str(out["amount"]) + " locked")
        choice = ask_number("Which locked output to unlock: ", len(locked))
        if choice is None:
            raise TxError("no locked output with this number")
        return builder.build_unstake(state, address, key, [locked[choice][0]])

    queued(service.submit(path, wallet_path, sender, build))


def cmd_pending(path):
    data, _, names = views(path)
    if not data["pending"]:
        print("No waiting transactions.")
        return
    outputs = all_outputs(data)
    for number, tx in enumerate(data["pending"], start=1):
        print("Waiting transaction " + str(number))
        print_tx(tx, names, outputs)


def cmd_create_block(path, wallet_path):
    block, rejected = service.add_block(path, wallet_path)
    state = replay(storage.load(path)["blocks"])
    for tx, reason in rejected:
        print("Removed from the waiting list: " + str(tx.get("id", "?"))[:16] + " -> " + reason)
    print("Block " + str(block["index"]) + " created by " + state.label(block["validator"]) + ", reward 10")
    print("  transactions: " + str(len(block["transactions"])))
    print("  Merkle root : " + block["merkle_root"])
    print("  hash        : " + block["hash"])


def cmd_verify(path):
    ok, message, state = verify_chain(storage.load(path)["blocks"])
    print(message)
    if ok:
        print("Total coins: " + str(state.total_coins()) + ", accounts created: " + str(state.faucets))


def cmd_blocks(path):
    data, state, names = views(path)
    blocks = data["blocks"]
    print("  #    txs  validator                  hash")
    for block in blocks:
        validator = state.label(block["validator"]) if block["validator"] else "-"
        print("  " + str(block["index"]).ljust(5) + str(len(block["transactions"])).ljust(5)
              + validator.ljust(27) + block["hash"][:16] + "...")
    number = ask_number("Block number for details (Enter to skip): ", len(blocks))
    if number is None:
        return
    block = blocks[number]
    print("--- Block " + str(number) + " ---")
    print("  time        : " + when(block["timestamp"]))
    print("  hash        : " + block["hash"])
    print("  prev hash   : " + block["prev_hash"])
    print("  Merkle root : " + block["merkle_root"])
    print("  validator   : " + (state.label(block["validator"]) if block["validator"] else "- (genesis)"))
    print("  signature   : " + (block["signature"][:32] + "..." if block["signature"] else "-"))
    outputs = all_outputs(data)
    print("  transactions (" + str(len(block["transactions"])) + "):")
    for position, tx in enumerate(block["transactions"], start=1):
        print("  [" + str(position) + "]")
        print_tx(tx, names, outputs)


def cmd_search(path):
    wanted = ask("Transaction id (or its first 6+ symbols): ").lower().rstrip(".")
    if len(wanted) < 6:
        print("Enter at least 6 symbols.")
        return
    data, _, names = views(path)
    found = [(b, tx) for b, tx in all_transactions(data) if tx["id"].startswith(wanted)]
    if not found:
        print("Transaction not found.")
    outputs = all_outputs(data)
    for block_number, tx in found:
        if block_number is None:
            print("Status: waiting")
        else:
            print("Status: confirmed, block " + str(block_number))
        print_tx(tx, names, outputs)


def cmd_history(path):
    name = ask("Account (name): ")
    data, state, names = views(path)
    address = names.address_by_name(name)
    if address is None:
        print("Unknown account.")
        return
    available, locked = state.balance(address)
    print("Account: " + names.label(address) + " Available: " + str(available) + " Locked: " + str(locked))
    print("  " + "Block".ljust(7) + "Type".ljust(10) + "From / To".ljust(24) + "Amount")
    outputs = all_outputs(data)
    for block_number, tx in all_transactions(data):
        received = sum(o["amount"] for o in tx["outputs"] if o["address"] == address)
        own = tx["sender"] == address
        if not own and received == 0:
            continue
        party, amount = "-", "+" + str(received)
        if tx["type"] == "transfer" and own:
            others = [o for o in tx["outputs"] if o["address"] != address]
            party = "to " + ", ".join(names.label(o["address"]).split(" ")[0] for o in others) if others else "to self"
            amount = "-" + str(sum(o["amount"] for o in others))
        elif tx["type"] == "transfer":
            party = "from " + names.label(tx["sender"]).split(" ")[0]
        elif tx["type"] == "stake":
            amount = "locked " + str(sum(o["amount"] for o in tx["outputs"] if o["locked"]))
        elif tx["type"] == "unstake":
            amount = "unlocked " + str(sum(outputs[(i["txid"], i["index"])]["amount"] for i in tx["inputs"]))
        block_text = "wait" if block_number is None else str(block_number)
        print("  " + block_text.ljust(7) + tx["type"].ljust(10) + party.ljust(24) + amount)


def cmd_proof(path):
    blocks = storage.load(path)["blocks"]
    number = ask_number("Block number: ", len(blocks))
    if number is None:
        print("No block with this number.")
        return
    block = blocks[number]
    records = [serialize(tx) for tx in block["transactions"]]
    for i, tx in enumerate(block["transactions"], start=1):
        print("  " + str(i) + ". " + tx["type"] + " " + tx["id"][:16] + "...")
    choice = ask_number("Transaction number: ", len(records) + 1)
    if not choice:
        print("No transaction with this number.")
        return
    record = records[choice - 1]
    proof = merkle_proof(records, choice - 1)
    print("Leaf hash  : " + sha256_hex(record))
    for step, (side, sibling, result) in enumerate(proof_steps(record, proof), start=1):
        print("Step " + str(step) + ": sibling on the " + side + " = " + sibling)
        print("        -> hash = " + result)
    print("Merkle root in block header: " + block["merkle_root"])
    belongs = verify_proof(record, proof, block["merkle_root"])
    print("Result: the transaction " + ("BELONGS" if belongs else "does NOT belong") + " to block " + str(number))


MENU = [
    ("1", "Create an account"), ("2", "Show accounts and balances"), ("3", "Send coins"),
    ("4", "Stake"), ("5", "Unstake"), ("6", "Show waiting transactions"), ("7", "Create block"),
    ("8", "Verify"), ("9", "Show blocks and block details"), ("10", "Find a transaction by ID"),
    ("11", "Transactions of an account"), ("12", "Check a transaction with a Merkle proof"), ("0", "Exit"),
]


def print_menu(path, wallet_path):
    try:
        count = str(len(storage.load(path)["blocks"]))
    except storage.StorageError:
        count = "?"
    print()
    print("=== My Blockchain (Proof of Stake) ===")
    print("author: " + AUTHOR)
    print("file: " + path + "   wallet: " + wallet_path)
    print("blocks: " + count)
    print()
    for key, title in MENU:
        print(key + ". " + title)
    footer()


def main():
    args = sys.argv[1:]
    path = args[0] if args else DEFAULT_FILE
    wallet_path = args[1] if len(args) > 1 else os.path.splitext(path)[0] + ".wallet.json"
    try:
        if service.init_chain(path, wallet_path):
            print("New chain created. Starting validator: " + service.STARTING_VALIDATOR + " (50 locked)")
    except (OSError, storage.StorageError) as error:
        print("Cannot create the chain: " + str(error))
        return

    commands = {
        "1": lambda: cmd_create_account(path, wallet_path), "2": lambda: cmd_accounts(path),
        "3": lambda: cmd_send(path, wallet_path), "4": lambda: cmd_stake(path, wallet_path),
        "5": lambda: cmd_unstake(path, wallet_path), "6": lambda: cmd_pending(path),
        "7": lambda: cmd_create_block(path, wallet_path), "8": lambda: cmd_verify(path),
        "9": lambda: cmd_blocks(path), "10": lambda: cmd_search(path),
        "11": lambda: cmd_history(path), "12": lambda: cmd_proof(path),
    }
    while True:
        print_menu(path, wallet_path)
        try:
            choice = ask("> ")
            if choice == "0":
                print("Bye!")
                footer()
                return
            if choice not in commands:
                print("Unknown command.")
                continue
            commands[choice]()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        except TxError as error:
            print("Rejected: " + str(error))
        except storage.StorageError as error:
            print("Error: " + str(error))
        except (KeyError, TypeError, ValueError, IndexError, AttributeError, OSError) as error:
            print("Error (is the file damaged? run Verify): " + repr(error))
        footer()


if __name__ == "__main__":
    main()
