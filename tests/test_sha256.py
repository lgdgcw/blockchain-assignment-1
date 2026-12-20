import unittest

from myhash import sha256_hex, count_different_bits


class TestSha256(unittest.TestCase):
    def test_empty_string(self):
        self.assertEqual(sha256_hex(""), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")

    def test_abc(self):
        self.assertEqual(sha256_hex("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_two_block_standard_vector(self):
        text = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"
        self.assertEqual(sha256_hex(text), "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1")

    def test_one_million_a(self):
        self.assertEqual(sha256_hex("a" * 1000000), "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0")

    def test_padding_boundaries(self):
        expected = {
            55: "9f4390f8d30c2dd92ec9f095b65e2b9ae9b0a925a5258e241c9f1e910f734318",
            56: "b35439a4ac6f0948b6d6f9e3c6af0f5f590ce20f1bde7090ef7970686ec6738a",
            63: "7d3e74a05d7db15bce4ad9ec0658ea98e3f06eeecf16b4c6fff2da457ddc2f34",
            64: "ffe054fe7ae0cb6dc65c3af9b61d5209f439851db43d0ba5997337df154668eb",
            65: "635361c48bb9eab14198e76ea8ab7f1a41685d6ad62aa9146d301d4f17eb0ae0",
        }
        for length, digest in expected.items():
            self.assertEqual(sha256_hex("a" * length), digest, "length " + str(length))

    def test_unicode(self):
        self.assertEqual(sha256_hex("Привет, блокчейн!"),
                         "09ff27ba1c311126bbea77fa7e61a09d91e4011ba80d3e8051873ddfeae22753")

    def test_bytes_and_str_agree(self):
        self.assertEqual(sha256_hex("abc"), sha256_hex(b"abc"))

    def test_deterministic_and_format(self):
        first = sha256_hex("same input")
        self.assertEqual(first, sha256_hex("same input"))
        self.assertEqual(len(first), 64)
        self.assertEqual(first, first.lower())

    def test_wrong_type(self):
        with self.assertRaises(TypeError):
            sha256_hex(123)

    def test_avalanche(self):
        a = sha256_hex("Hello, blockchain!")
        b = sha256_hex("Hello, blockchain?")
        changed = count_different_bits(a, b)
        self.assertGreater(changed, 80)
        self.assertLess(changed, 176)

    def test_count_different_bits(self):
        self.assertEqual(count_different_bits("00", "ff"), 8)
        self.assertEqual(count_different_bits("0f", "0f"), 0)


if __name__ == "__main__":
    unittest.main()
