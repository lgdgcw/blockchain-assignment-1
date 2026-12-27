"""Правила транзакций, Proof of Stake, проверка цепочки и файлы."""
import copy
import os
import tempfile
import unittest

from blockchain import builder, service, storage, wallet
from blockchain import transaction as t
from blockchain.pos import select_validator, next_validator
from blockchain.rules import check_transaction, filter_pending
from blockchain.transaction import TxError
from blockchain.verify import verify_chain


class ChainCase(unittest.TestCase):
    """George, Alice и Bob; Alice уже отправила Bob 30."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.path = os.path.join(cls.folder.name, "chain.json")
        cls.wallet = os.path.join(cls.folder.name, "wallet.json")
        service.init_chain(cls.path, cls.wallet)
        service.create_account(cls.path, cls.wallet, "Alice")
        service.create_account(cls.path, cls.wallet, "Bob")
        service.add_block(cls.path, cls.wallet)
        _, state = service.open_valid(cls.path)
        cls.george = state.address_by_name("George")
        cls.alice = state.address_by_name("Alice")
        cls.bob = state.address_by_name("Bob")
        service.submit(cls.path, cls.wallet, "Alice",
                       lambda s, a, k: builder.build_transfer(s, a, k, cls.bob, 30, "lunch"))
        service.add_block(cls.path, cls.wallet)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        data, self.state = service.open_valid(self.path)
        self.blocks = data["blocks"]
        self.alice_key = wallet.private_key(self.wallet, self.alice)
        self.bob_key = wallet.private_key(self.wallet, self.bob)
        self.george_key = wallet.private_key(self.wallet, self.george)

    def rejected(self, tx, reason, state=None):
        with self.assertRaises(TxError) as context:
            check_transaction(tx, state or self.state)
        self.assertIn(reason, str(context.exception))

    def signed(self, kind, inputs, outputs, sender=None, key=None):
        return t.sign_tx(t.make_tx(kind, inputs, outputs, "", sender or self.alice), key or self.alice_key)

    def alice_input(self):
        return self.state.outputs_of(self.alice, False)[0]


class TestRules(ChainCase):
    def test_balances(self):
        self.assertEqual(self.state.balance(self.alice), (70, 0))
        self.assertEqual(self.state.balance(self.bob), (130, 0))
        self.assertEqual(self.state.balance(self.george), (20, 50))

    def test_missing_input(self):
        tx = self.signed("transfer", [("0" * 64, 0)], [t.output(self.bob, 1)])
        self.rejected(tx, "does not exist")

    def test_output_used_twice(self):
        key, out = self.alice_input()
        tx = self.signed("transfer", [key, key], [t.output(self.bob, out["amount"] * 2)])
        self.rejected(tx, "used twice")

    def test_two_waiting_transactions(self):
        key, out = self.alice_input()
        first = self.signed("transfer", [key], [t.output(self.bob, out["amount"])])
        second = self.signed("transfer", [key], [t.output(self.george, out["amount"])])
        _, accepted, rejected = filter_pending(self.state, [first, second])
        self.assertEqual(accepted, [first])
        self.assertIn("already spent", rejected[0][1])

    def test_foreign_input(self):
        key, out = self.alice_input()
        tx = self.signed("transfer", [key], [t.output(self.bob, out["amount"])], self.bob, self.bob_key)
        self.rejected(tx, "does not belong")

    def test_wrong_signature(self):
        key, out = self.alice_input()
        tx = self.signed("transfer", [key], [t.output(self.bob, out["amount"])], key=self.bob_key)
        self.rejected(tx, "wrong signature")

    def test_changed_receiver(self):
        tx = builder.build_transfer(self.state, self.alice, self.alice_key, self.bob, 5)
        tx["outputs"][0]["address"] = self.george
        tx["id"] = t.compute_id(tx)
        self.rejected(tx, "wrong signature")

    def test_bad_amounts(self):
        key, _ = self.alice_input()
        for amount, reason in ((0, "greater than zero"), (-5, "greater than zero"), (1.5, "whole")):
            self.rejected(self.signed("transfer", [key], [t.output(self.bob, amount)]), reason)

    def test_sum_mismatch(self):
        key, out = self.alice_input()
        tx = self.signed("transfer", [key], [t.output(self.bob, out["amount"] + 1)])
        self.rejected(tx, "not equal")

    def test_not_enough(self):
        with self.assertRaises(TxError):
            builder.build_transfer(self.state, self.alice, self.alice_key, self.bob, 500)

    def test_locked_output(self):
        key, out = self.state.outputs_of(self.george, True)[0]
        for kind in ("transfer", "stake"):
            tx = self.signed(kind, [key], [t.output(self.george, 50, kind == "stake")],
                             self.george, self.george_key)
            self.rejected(tx, "locked")

    def test_last_stake_cannot_leave(self):
        key = self.state.outputs_of(self.george, True)[0][0]
        tx = builder.build_unstake(self.state, self.george, self.george_key, [key])
        self.rejected(tx, "no locked coins")

    def test_stake_and_unstake(self):
        state = self.state.copy()
        stake = builder.build_stake(state, self.bob, self.bob_key, 50)
        check_transaction(stake, state)
        state.apply(stake)
        self.assertEqual(state.balance(self.bob), (80, 50))
        with self.assertRaises(TxError):
            builder.build_transfer(state, self.bob, self.bob_key, self.alice, 130)
        unstake = builder.build_unstake(state, self.bob, self.bob_key, [state.outputs_of(self.bob, True)[0][0]])
        check_transaction(unstake, state)
        state.apply(unstake)
        self.assertEqual(state.balance(self.bob), (130, 0))


class TestProofOfStake(ChainCase):
    def test_selection_is_repeatable_and_proportional(self):
        stakes = {"a": 50, "b": 30, "c": 20}
        wins = {"a": 0, "b": 0, "c": 0}
        for number in range(2000):
            chosen = select_validator(stakes, "f" * 64, number)
            self.assertEqual(chosen, select_validator(dict(reversed(list(stakes.items()))), "f" * 64, number))
            wins[chosen] += 1
        for name, stake in stakes.items():
            self.assertAlmostEqual(wins[name] / 2000, stake / 100, delta=0.05)

    def test_blocks_signed_by_selected_validator(self):
        self.assertEqual(self.blocks[1]["validator"], self.george)
        self.assertTrue(t.verify_signature(self.blocks[1]["hash"], self.blocks[1]["signature"], self.george))

    def test_wallet_without_key(self):
        with self.assertRaises(TxError) as context:
            service.add_block(self.path, os.path.join(self.folder.name, "empty.json"))
        self.assertIn("turn of George", str(context.exception))
        self.assertEqual(next_validator(self.blocks, self.state), self.george)

    def test_rewards_have_different_ids(self):
        self.assertNotEqual(self.blocks[1]["transactions"][0]["id"], self.blocks[2]["transactions"][0]["id"])


class TestVerify(ChainCase):
    def assertBroken(self, blocks, text):
        ok, message, _ = verify_chain(blocks)
        self.assertFalse(ok)
        self.assertIn(text, message)

    def test_valid(self):
        self.assertTrue(verify_chain(self.blocks)[0])
        self.assertEqual(self.state.total_coins(), 50 + 100 * 2 + 10 * 2)

    def test_header_and_body_changes(self):
        for field, value, reason in (("index", 7, "block number"), ("prev_hash", "f" * 64, "previous"),
                                     ("merkle_root", "a" * 64, "Merkle"), ("timestamp", 1, "block hash"),
                                     ("signature", "1", "signature of the validator")):
            blocks = copy.deepcopy(self.blocks)
            blocks[2][field] = value
            self.assertBroken(blocks, reason)

    def test_malformed(self):
        blocks = copy.deepcopy(self.blocks)
        del blocks[1]["transactions"][0]["outputs"]
        self.assertBroken(blocks, "Block 1: malformed")

    def test_four_attacks(self):
        import attacks
        for attack, reason in ((attacks.changed_amount, "wrong signature"), (attacks.double_spend, "already spent"),
                               (attacks.forged_signature, "wrong signature"),
                               (attacks.wrong_validator, "wrong validator")):
            data = {"blocks": copy.deepcopy(self.blocks)}
            number, position = attacks.find_transfer(data["blocks"])
            attack(data, number, position, self.wallet)
            self.assertBroken(data["blocks"], reason)


class TestStorage(unittest.TestCase):
    def test_corrupted_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "chain.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{ not json")
            with self.assertRaises(storage.StorageError):
                storage.load(path)


if __name__ == "__main__":
    unittest.main()