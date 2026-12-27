import unittest

from asymmetric import generate_keys, encrypt, decrypt, apply_key
from asymmetric.mathutils import mod_pow, mod_inverse, is_probable_prime
from signature import sign, verify

PUBLIC, PRIVATE = generate_keys()
OTHER_PUBLIC, OTHER_PRIVATE = generate_keys()


class TestRSA(unittest.TestCase):
    def test_small_reference(self):
        self.assertEqual(apply_key(65, (3233, 17)), 2790)
        self.assertEqual(apply_key(2790, (3233, 2753)), 65)

    def test_math(self):
        self.assertEqual(mod_pow(4, 13, 497), 445)
        self.assertEqual(mod_inverse(17, 3120), 2753)
        self.assertTrue(is_probable_prime(2 ** 127 - 1))
        for composite in (1, 561, 41041, 101 * 103):
            self.assertFalse(is_probable_prime(composite))

    def test_keys(self):
        self.assertGreaterEqual(PUBLIC[0].bit_length(), 512)
        self.assertNotEqual(PUBLIC, OTHER_PUBLIC)

    def test_long_text_roundtrip(self):
        text = "\x00 Привет, blockchain! " * 20
        self.assertEqual(decrypt(encrypt(text, PUBLIC), PRIVATE), text)

    def test_wrong_key(self):
        cipher = encrypt("secret", PUBLIC)
        try:
            result = decrypt(cipher, OTHER_PRIVATE)
        except ValueError:
            return
        self.assertNotEqual(result, "secret")


class TestSignature(unittest.TestCase):
    def test_three_cases(self):
        value = sign("Alice -> Bob: 30", PRIVATE)
        self.assertTrue(verify("Alice -> Bob: 30", value, PUBLIC))
        self.assertFalse(verify("Alice -> Bob: 300", value, PUBLIC))
        self.assertFalse(verify("Alice -> Bob: 30", value, OTHER_PUBLIC))


if __name__ == "__main__":
    unittest.main()
