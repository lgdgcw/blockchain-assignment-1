"""Эксперимент: доли блоков при ставках 50 / 30 / 20.
Запуск:  python experiment.py [число_блоков]   (по умолчанию 200, минимум 100)
Создаёт заново experiment.json и experiment.wallet.json.
"""
import os
import sys

from blockchain import builder, service, storage, wallet
from blockchain.pos import create_block, next_validator
from blockchain.verify import verify_chain

PATH, WALLET = "experiment.json", "experiment.wallet.json"


def main():
    count = max(100, int(sys.argv[1])) if len(sys.argv) > 1 else 200
    for name in (PATH, WALLET):
        if os.path.exists(name):
            os.remove(name)
    service.init_chain(PATH, WALLET)
    for name in ("Bob", "Carol"):
        service.create_account(PATH, WALLET, name)
    service.add_block(PATH, WALLET)
    for name, amount in (("Bob", 30), ("Carol", 20)):
        service.submit(PATH, WALLET, name,
                       lambda state, address, key, a=amount: builder.build_stake(state, address, key, a))
    service.add_block(PATH, WALLET)

    data, state = service.open_valid(PATH)
    stakes = state.stakes()          # во время эксперимента ставки не меняются
    wins = {address: 0 for address in stakes}
    for _ in range(count):
        validator = next_validator(data["blocks"], state)
        block, _ = create_block(data["blocks"], state, [], wallet.private_key(WALLET, validator))
        data["blocks"].append(block)
        state.apply(block["transactions"][0])
        wins[validator] += 1
    storage.save(PATH, data)

    total = sum(stakes.values())
    print("Experiment: " + str(count) + " blocks")
    print("Validator   Stake  Stake share  Blocks  Block share")
    for address in sorted(stakes, key=lambda a: -stakes[a]):
        print(state.names[address].ljust(12) + str(stakes[address]).ljust(7)
              + (str(round(100 * stakes[address] / total, 1)) + "%").ljust(13)
              + str(wins[address]).ljust(8) + str(round(100 * wins[address] / count, 1)) + "%")
    print(verify_chain(data["blocks"])[1])
    print("own work")


if __name__ == "__main__":
    main()
