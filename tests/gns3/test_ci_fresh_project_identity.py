import unittest

from ci_fresh_project_identity import parse_created_project_id


class ProjectIdentityTests(unittest.TestCase):

    def test_valid_new_project_id(self):
        output = (
            "CREATED PROJECT ID: "
            "11111111-2222-4333-8444-555555555555\n"
            "RESULT: EMPTY CI PROJECT CREATED\n"
        )
        self.assertEqual(
            parse_created_project_id(output),
            "11111111-2222-4333-8444-555555555555",
        )

    def test_protected_project_rejected(self):
        output = (
            "CREATED PROJECT ID: "
            "3e1bd631-1ce4-4aa8-bb1a-4479ca5beeee\n"
            "RESULT: EMPTY CI PROJECT CREATED\n"
        )
        with self.assertRaisesRegex(RuntimeError, "protected"):
            parse_created_project_id(output)

    def test_missing_success_rejected(self):
        output = (
            "CREATED PROJECT ID: "
            "11111111-2222-4333-8444-555555555555\n"
        )
        with self.assertRaisesRegex(RuntimeError, "success"):
            parse_created_project_id(output)

    def test_duplicate_project_ids_rejected(self):
        output = (
            "CREATED PROJECT ID: "
            "11111111-2222-4333-8444-555555555555\n"
            "CREATED PROJECT ID: "
            "22222222-3333-4444-8555-666666666666\n"
            "RESULT: EMPTY CI PROJECT CREATED\n"
        )
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            parse_created_project_id(output)

    def test_invalid_uuid_rejected(self):
        output = (
            "CREATED PROJECT ID: invalid-id\n"
            "RESULT: EMPTY CI PROJECT CREATED\n"
        )
        with self.assertRaises(RuntimeError):
            parse_created_project_id(output)


if __name__ == "__main__":
    unittest.main()
