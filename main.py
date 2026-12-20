"""Консольный клиент учебного блокчейна.
Запуск:  python main.py
"""
import sys
import time

from blockchain import storage
from blockchain.block import DIFFICULTY_PREFIX
from blockchain.merkle import merkle_proof, proof_steps, verify_proof
from blockchain.mining import mine_block
from blockchain.verify import verify_chain
from myhash import sha256_hex

AUTHOR = "Aruzhan Khamitova"
DEFAULT_FILE = "chain.json"


def is_valid_miner_name(name):
    if len(name) == 0 or len(name) > 20:
        return False
    for ch in name:
        if not (ch.isalnum() or ch in "_-"):
            return False
    return True


def ask_int(prompt):
    """Просит ввести целое число; возвращает None при пустом или неверном вводе."""
    text = input(prompt).strip()
    if text == "":
        return None
    if not text.isdigit():
        print("Нужно ввести неотрицательное целое число.")
        return None
    return int(text)


def print_menu(miner, path, data):
    count = len(data["blocks"]) if data is not None else "?"
    print()
    print("=== My Blockchain ===")
    print("Miner: " + miner)
    print("author: " + AUTHOR)
    print("file: " + path)
    print("blocks: " + str(count))
    print()
    print("1. Add a record")
    print("2. Show waiting records")
    print("3. Mine")
    print("4. Verify")
    print("5. Show blocks and block details")
    print("6. Check a record with a Merkle proof")
    print("0. Exit")


def cmd_add(path, data):
    record = input("Record (e.g. Alice -> Bob: 30): ").strip()
    if record == "":
        print("Empty record, nothing added.")
        return
    if record.lower().startswith("reward"):
        print("Records starting with 'reward' are reserved for mining rewards.")
        return
    data["pending"].append(record)
    storage.save(path, data)
    print("Record added. Waiting records: " + str(len(data["pending"])))


def cmd_show_pending(data):
    if len(data["pending"]) == 0:
        print("No waiting records.")
        return
    print("Waiting records:")
    for i, record in enumerate(data["pending"], start=1):
        print("  " + str(i) + ". " + record)


def cmd_mine(path, data, miner):
    ok, message = verify_chain(data["blocks"])
    if not ok:
        print("Cannot mine on a broken chain -> " + message)
        return
    print("Mining (PoW: hash must start with '" + DIFFICULTY_PREFIX + "')...")
    started = time.time()
    block = mine_block(data["blocks"], data["pending"], miner)
    elapsed = time.time() - started
    data["blocks"].append(block)
    data["pending"] = []
    storage.save(path, data)
    print("Block mined in " + str(round(elapsed, 3)) + " s")
    print("  block number : " + str(block["index"]))
    print("  records      : " + str(len(block["records"])))
    print("  Merkle root  : " + block["merkle_root"])
    print("  nonce        : " + str(block["nonce"]))
    print("  block hash   : " + block["hash"])


def cmd_verify(data):
    ok, message = verify_chain(data["blocks"])
    print(message)


def print_block_details(block):
    print("--- Block " + str(block["index"]) + " ---")
    print("  time        : " + time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(block["timestamp"])))
    print("  prev hash   : " + block["prev_hash"])
    print("  Merkle root : " + block["merkle_root"])
    print("  miner       : " + block["miner"])
    print("  nonce       : " + str(block["nonce"]))
    print("  hash        : " + block["hash"])
    print("  records (" + str(len(block["records"])) + "):")
    for i, record in enumerate(block["records"], start=1):
        print("    " + str(i) + ". " + record)


def cmd_blocks(data):
    print("  #  records  miner       nonce  hash")
    for block in data["blocks"]:
        try:
            line = "  " + str(block["index"]).ljust(3) + str(len(block["records"])).ljust(9) \
                   + str(block["miner"]).ljust(12) + str(block["nonce"]).ljust(7) + block["hash"][:16] + "..."
        except (KeyError, TypeError):
            line = "  ?  (malformed block)"
        print(line)
    number = ask_int("Block number for details (Enter to skip): ")
    if number is None:
        return
    if number >= len(data["blocks"]):
        print("No block with this number.")
        return
    try:
        print_block_details(data["blocks"][number])
    except (KeyError, TypeError):
        print("Block " + str(number) + " is malformed and cannot be shown.")


def cmd_proof(data):
    number = ask_int("Block number: ")
    if number is None or number >= len(data["blocks"]):
        print("No block with this number.")
        return
    block = data["blocks"][number]
    records = block["records"]
    for i, record in enumerate(records, start=1):
        print("  " + str(i) + ". " + record)
    choice = ask_int("Record number: ")
    if choice is None or choice < 1 or choice > len(records):
        print("No record with this number.")
        return
    record = records[choice - 1]
    proof = merkle_proof(records, choice - 1)

    print("Record     : " + record)
    print("Leaf hash  : " + sha256_hex(record))
    for step, (side, sibling, result) in enumerate(proof_steps(record, proof), start=1):
        print("Step " + str(step) + ": sibling on the " + side + " = " + sibling)
        print("        -> hash = " + result)
    print("Merkle root in block header: " + block["merkle_root"])
    # Проверка использует только запись, доказательство и корень из заголовка.
    if verify_proof(record, proof, block["merkle_root"]):
        print("Result: the record BELONGS to block " + str(number))
    else:
        print("Result: the record does NOT belong to block " + str(number))


def main():
    args = sys.argv[1:]
    miner = args[0] if len(args) >= 1 else input("Miner name: ").strip()
    path = args[1] if len(args) >= 2 else DEFAULT_FILE
    if not is_valid_miner_name(miner):
        print("Miner name: 1-20 symbols, letters/digits/_/- only.")
        return

    try:
        if storage.init_file_if_missing(path):
            print("New blockchain file created with a genesis block: " + path)
    except OSError as error:
        print("Cannot create file: " + str(error))
        return

    while True:
        try:
            data = storage.load(path)          # актуальное состояние перед показом меню
        except storage.StorageError:
            data = None
        print_menu(miner, path, data)
        try:
            choice = input("> ").strip()
        except EOFError:
            print()
            return
        if choice == "0":
            print("Bye!")
            return
        if choice not in ("1", "2", "3", "4", "5", "6"):
            print("Unknown command.")
            continue
        try:
            data = storage.load(path)          # и ещё раз перед самой командой (блоки из другого окна)
        except storage.StorageError as error:
            print("Error: " + str(error))
            continue
        try:
            if choice == "1":
                cmd_add(path, data)
            elif choice == "2":
                cmd_show_pending(data)
            elif choice == "3":
                cmd_mine(path, data, miner)
            elif choice == "4":
                cmd_verify(data)
            elif choice == "5":
                cmd_blocks(data)
            elif choice == "6":
                cmd_proof(data)
        except EOFError:
            print()
            return
        except (KeyError, TypeError, OSError) as error:
            print("Error while executing command: " + str(error))


if __name__ == "__main__":
    main()
