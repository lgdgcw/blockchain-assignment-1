import unittest

from blockchain.merkle import merkle_root, merkle_proof, verify_proof, hash_pair
from myhash import sha256_hex


class TestMerkle(unittest.TestCase):
    def test_two_records_reference(self):
        self.assertEqual(merkle_root(["a", "b"]),
                         "62af5c3cb8da3e4f25061e829ebeea5c7513c54949115b1acc225930a90154da")

    def test_three_records_reference(self):
        self.assertEqual(merkle_root(["a", "b", "c"]),
                         "0bdf27bf7ec894ca7cadfe491ec1a3ece840f117989e8c5e9bd7086467bf6c38")

    def test_single_record_root_is_its_hash(self):
        self.assertEqual(merkle_root(["a"]), sha256_hex("a"))

    def test_odd_level_duplicates_last(self):
        h = [sha256_hex(x) for x in "abc"]
        manual = hash_pair(hash_pair(h[0], h[1]), hash_pair(h[2], h[2]))
        self.assertEqual(merkle_root(["a", "b", "c"]), manual)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            merkle_root([])

    def test_changed_record_changes_root(self):
        self.assertNotEqual(merkle_root(["a", "b", "c"]), merkle_root(["a", "b", "x"]))

    def test_order_matters(self):
        self.assertNotEqual(merkle_root(["a", "b"]), merkle_root(["b", "a"]))

    def test_proof_for_every_record_and_size(self):
        for size in range(1, 12):
            records = ["rec " + str(i) for i in range(size)]
            root = merkle_root(records)
            for i in range(size):
                proof = merkle_proof(records, i)
                self.assertTrue(verify_proof(records[i], proof, root), "size " + str(size) + " index " + str(i))

    def test_proof_rejects_wrong_record(self):
        records = ["a", "b", "c", "d"]
        root = merkle_root(records)
        proof = merkle_proof(records, 1)
        self.assertFalse(verify_proof("not b", proof, root))

    def test_proof_rejects_wrong_root(self):
        records = ["a", "b", "c", "d"]
        proof = merkle_proof(records, 2)
        self.assertFalse(verify_proof("c", proof, merkle_root(["a", "b", "c", "x"])))

    def test_proof_rejects_tampered_sibling(self):
        records = ["a", "b", "c", "d"]
        root = merkle_root(records)
        proof = merkle_proof(records, 0)
        proof[0] = (sha256_hex("fake"), proof[0][1])
        self.assertFalse(verify_proof("a", proof, root))

    def test_proof_index_out_of_range(self):
        with self.assertRaises(IndexError):
            merkle_proof(["a"], 1)


if __name__ == "__main__":
    unittest.main()
