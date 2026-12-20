import copy
import os
import tempfile
import unittest

from blockchain import storage
from blockchain.block import create_genesis_block, compute_block_hash, GENESIS_PREV_HASH
from blockchain.merkle import merkle_root
from blockchain.mining import mine_block, reward_record
from blockchain.verify import verify_chain


def build_chain(block_count=4):
    blocks = [create_genesis_block()]
    for i in range(1, block_count):
        pending = ["Alice -> Bob: " + str(i), "Bob -> Carol: " + str(i * 2), "Carol -> Alice: " + str(i * 3)]
        blocks.append(mine_block(blocks, pending, "Miner" + str(i % 2 + 1)))
    return blocks


def remine(blocks, start):
    """Атака: пересчитать корень, nonce и ссылки для блока start и всех следующих."""
    from blockchain.block import hash_header
    for i in range(start, len(blocks)):
        block = blocks[i]
        block["prev_hash"] = blocks[i - 1]["hash"]
        block["merkle_root"] = merkle_root(block["records"])
        nonce = 0
        while not hash_header(block["index"], block["timestamp"], block["prev_hash"],
                              block["merkle_root"], block["miner"], nonce).startswith("00"):
            nonce += 1
        block["nonce"] = nonce
        block["hash"] = compute_block_hash(block)


class TestMining(unittest.TestCase):
    def test_genesis(self):
        genesis = create_genesis_block()
        self.assertEqual(genesis["index"], 0)
        self.assertEqual(genesis["prev_hash"], GENESIS_PREV_HASH)
        self.assertEqual(len(genesis["records"]), 1)
        self.assertEqual(genesis["hash"], compute_block_hash(genesis))

    def test_mined_block_properties(self):
        blocks = [create_genesis_block()]
        block = mine_block(blocks, ["Alice -> Bob: 30"], "Miner1")
        self.assertTrue(block["hash"].startswith("00"))
        self.assertEqual(block["hash"], compute_block_hash(block))
        self.assertEqual(block["prev_hash"], blocks[0]["hash"])
        self.assertEqual(block["records"][0], "reward -> Miner1: 50")
        self.assertEqual(block["records"][1], "Alice -> Bob: 30")
        self.assertEqual(block["merkle_root"], merkle_root(block["records"]))
        self.assertEqual(block["index"], 1)

    def test_mine_with_no_pending_has_only_reward(self):
        blocks = [create_genesis_block()]
        block = mine_block(blocks, [], "Miner2")
        self.assertEqual(block["records"], [reward_record("Miner2")])
        self.assertEqual(block["merkle_root"], merkle_root(block["records"]))

    def test_nonce_starts_from_zero_and_is_minimal(self):
        from blockchain.block import hash_header
        blocks = [create_genesis_block()]
        block = mine_block(blocks, [], "Miner1")
        for nonce in range(block["nonce"]):
            h = hash_header(block["index"], block["timestamp"], block["prev_hash"],
                            block["merkle_root"], block["miner"], nonce)
            self.assertFalse(h.startswith("00"))


class TestVerify(unittest.TestCase):
    def setUp(self):
        self.blocks = build_chain(4)

    def test_valid_chain(self):
        self.assertEqual(verify_chain(self.blocks), (True, "Blockchain is valid"))

    def test_only_genesis_is_valid(self):
        self.assertTrue(verify_chain([create_genesis_block()])[0])

    def test_changed_record(self):
        self.blocks[2]["records"][1] = "Alice -> Mallory: 1000"
        self.assertEqual(verify_chain(self.blocks), (False, "Block 2: wrong Merkle root"))

    def test_changed_record_in_genesis(self):
        self.blocks[0]["records"][0] = "fake genesis"
        self.assertEqual(verify_chain(self.blocks), (False, "Block 0: wrong Merkle root"))

    def test_changed_nonce(self):
        self.blocks[1]["nonce"] += 1
        self.assertEqual(verify_chain(self.blocks), (False, "Block 1: wrong block hash"))

    def test_changed_timestamp(self):
        self.blocks[3]["timestamp"] += 5
        self.assertEqual(verify_chain(self.blocks), (False, "Block 3: wrong block hash"))

    def test_changed_prev_hash(self):
        self.blocks[2]["prev_hash"] = "f" * 64
        self.assertEqual(verify_chain(self.blocks), (False, "Block 2: wrong previous block hash"))

    def test_changed_block_number(self):
        self.blocks[2]["index"] = 7
        self.assertEqual(verify_chain(self.blocks), (False, "Block 2: wrong block number"))

    def test_stored_hash_replaced(self):
        self.blocks[1]["hash"] = "00" + "a" * 62
        self.assertEqual(verify_chain(self.blocks), (False, "Block 1: wrong block hash"))

    def test_recomputed_hash_without_mining_breaks_pow_or_link(self):
        block = self.blocks[1]
        block["records"][0] = "reward -> Miner1: 5000"
        block["merkle_root"] = merkle_root(block["records"])
        block["hash"] = compute_block_hash(block)
        ok, message = verify_chain(self.blocks)
        self.assertFalse(ok)
        self.assertTrue(message.startswith("Block 1: Proof of Work") or message.startswith("Block 2: wrong previous"))

    def test_malformed_blocks(self):
        broken = copy.deepcopy(self.blocks)
        del broken[2]["nonce"]
        self.assertEqual(verify_chain(broken), (False, "Block 2: malformed block"))
        broken = copy.deepcopy(self.blocks)
        broken[1]["records"] = []
        self.assertEqual(verify_chain(broken), (False, "Block 1: malformed block"))
        self.assertFalse(verify_chain([])[0])

    def test_full_remine_is_not_detected(self):
        """Известное ограничение: если перемайнить изменённый блок И ВСЕ следующие, Verify этого не заметит.
        В реальном Bitcoin это нереально из-за огромной сложности и 'самой длинной цепи' в сети."""
        self.blocks[1]["records"][1] = "Alice -> Mallory: 1000"
        remine(self.blocks, 1)
        self.assertEqual(verify_chain(self.blocks), (True, "Blockchain is valid"))


class TestStorage(unittest.TestCase):
    def test_roundtrip_and_init(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "chain.json")
            self.assertTrue(storage.init_file_if_missing(path))
            self.assertFalse(storage.init_file_if_missing(path))
            data = storage.load(path)
            self.assertEqual(len(data["blocks"]), 1)
            data["pending"].append("Alice -> Bob: 1")
            data["blocks"].append(mine_block(data["blocks"], data["pending"], "Miner1"))
            data["pending"] = []
            storage.save(path, data)
            again = storage.load(path)
            self.assertEqual(len(again["blocks"]), 2)
            self.assertTrue(verify_chain(again["blocks"])[0])

    def test_two_clients_share_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "chain.json")
            storage.init_file_if_missing(path)
            first = storage.load(path)
            first["pending"] = ["Alice -> Bob: 30"]
            first["blocks"].append(mine_block(first["blocks"], first["pending"], "Miner1"))
            first["pending"] = []
            storage.save(path, first)
            second = storage.load(path)                      # "второе окно" перечитывает файл
            self.assertEqual(len(second["blocks"]), 2)
            second["blocks"].append(mine_block(second["blocks"], ["Bob -> Carol: 5"], "Miner2"))
            storage.save(path, second)
            self.assertTrue(verify_chain(storage.load(path)["blocks"])[0])

    def test_corrupted_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "chain.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{ not json")
            with self.assertRaises(storage.StorageError):
                storage.load(path)
            with self.assertRaises(storage.StorageError):
                storage.load(os.path.join(folder, "missing.json"))


if __name__ == "__main__":
    unittest.main()
