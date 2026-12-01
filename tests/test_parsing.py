import unittest

from slopsquat_watch.names import actor_id, name_id, normalize
from slopsquat_watch.registries import (ABSENT, HELD, REGISTERED, UNPUBLISHED, check_npm, check_pypi, parse_npm,
                                        parse_pypi, to_utc_iso)
from tests.helpers import fake_client, npm_doc, pypi_doc

KEY = b"test-key"


class TestNames(unittest.TestCase):
    def test_pypi_normalization_pep503(self):
        self.assertEqual(normalize("pypi", "Fixture_Pkg.Alpha"), "fixture-pkg-alpha")
        self.assertEqual(normalize("pypi", "fixture--pkg__alpha"), "fixture-pkg-alpha")

    def test_npm_keeps_scope(self):
        self.assertEqual(normalize("npm", " @Fixture/Pkg "), "@fixture/pkg")

    def test_equivalent_names_share_id(self):
        self.assertEqual(name_id(KEY, "pypi", "Fixture_Pkg"), name_id(KEY, "pypi", "fixture-pkg"))

    def test_id_depends_on_key_and_ecosystem(self):
        self.assertNotEqual(name_id(KEY, "pypi", "fixture-pkg"), name_id(b"other", "pypi", "fixture-pkg"))
        self.assertNotEqual(name_id(KEY, "pypi", "fixture-pkg"), name_id(KEY, "npm", "fixture-pkg"))

    def test_actor_id_not_equal_name_id(self):
        self.assertNotEqual(actor_id(KEY, "npm", "fixture-pkg"), name_id(KEY, "npm", "fixture-pkg"))

    def test_rejects_empty_and_unknown(self):
        with self.assertRaises(ValueError):
            normalize("pypi", "  ")
        with self.assertRaises(ValueError):
            normalize("cargo", "x")
        with self.assertRaises(ValueError):
            name_id(b"", "pypi", "x")


class TestTimes(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(to_utc_iso("2024-05-01T10:00:00.123Z"), "2024-05-01T10:00:00Z")
        self.assertEqual(to_utc_iso("2024-05-01T10:00:00.123456Z"), "2024-05-01T10:00:00Z")
        self.assertEqual(to_utc_iso("2024-05-01T10:00:00"), "2024-05-01T10:00:00Z")  # naive = UTC
        self.assertEqual(to_utc_iso("2024-05-01T12:00:00+02:00"), "2024-05-01T10:00:00Z")
        self.assertIsNone(to_utc_iso("not a date"))
        self.assertIsNone(to_utc_iso(None))


class TestParsePypi(unittest.TestCase):
    def test_full_document(self):
        doc = pypi_doc(version="2.0", releases={
            "1.0": [{"upload_time_iso_8601": "2021-01-02T00:00:00Z", "packagetype": "sdist", "yanked": True}],
            "2.0": [{"upload_time_iso_8601": "2022-03-04T00:00:00Z", "packagetype": "sdist"},
                    {"upload_time_iso_8601": "2022-03-04T00:05:00Z", "packagetype": "bdist_wheel"}],
            "3.0rc1": [],  # registered version with no files
        }, roles=(("Maintainer", "bob"), ("Owner", "alice")), dist_types=("sdist", "bdist_wheel"),
            project_urls={"Source": "https://github.com/fixture/pkg"})
        f = parse_pypi(doc)
        self.assertEqual(f.state, REGISTERED)
        self.assertEqual(f.latest_version, "2.0")
        self.assertEqual(f.version_count, 3)
        self.assertEqual(f.release_times, [{"version": "1.0", "at": "2021-01-02T00:00:00Z"},
                                           {"version": "2.0", "at": "2022-03-04T00:00:00Z"}])
        self.assertEqual(f.created_at, "2021-01-02T00:00:00Z")
        self.assertEqual(f.maintainers, ["alice", "bob"])
        self.assertEqual(f.dist_types_latest, ["bdist_wheel", "sdist"])
        self.assertEqual(f.yanked_count, 1)
        self.assertEqual(f.repo_urls, ["https://github.com/fixture/pkg"])

    def test_missing_optional_fields(self):
        f = parse_pypi({"info": {"version": "0.1"}})
        self.assertEqual(f.version_count, 1)
        self.assertEqual(f.maintainers, [])
        self.assertIsNone(f.created_at)
        self.assertIsNone(f.description)

    def test_check_404_is_absent(self):
        client, opener = fake_client({})
        f = check_pypi(client, "Fixture_Pkg")
        self.assertEqual((f.state, f.exists, f.http_status), (ABSENT, False, 404))
        self.assertEqual(opener.requests[0].full_url, "https://pypi.org/pypi/fixture-pkg/json")


class TestParseNpm(unittest.TestCase):
    def test_install_hooks_and_hashes(self):
        doc = npm_doc(versions={
            "1.0.0": {"scripts": {"test": "x", "postinstall": "node setup.js"}},
            "1.0.1": {"scripts": {"preinstall": "sh run.sh", "postinstall": "node setup.js"}},
            "1.0.2": {"scripts": {"install": "   "}},  # whitespace-only does not count
        })
        f = parse_npm(doc)
        self.assertEqual(f.install_hooks, {"postinstall": ["1.0.0", "1.0.1"], "preinstall": ["1.0.1"]})
        self.assertEqual(len(f.install_script_sha256), 2)
        self.assertEqual(f.version_count, 3)
        self.assertEqual(f.latest_version, "1.0.2")

    def test_maintainers_include_publishers(self):
        doc = npm_doc(versions={"1.0.0": {"_npmUser": {"name": "publisher-x", "email": "x@example.invalid"}}},
                      maintainers=("maint-a",))
        self.assertEqual(parse_npm(doc).maintainers, ["maint-a", "publisher-x"])

    def test_gypfile(self):
        self.assertTrue(parse_npm(npm_doc(versions={"1.0.0": {"gypfile": True}})).native_build)

    def test_repository_forms(self):
        f = parse_npm(npm_doc(repository={"type": "git", "url": "git+https://github.com/fixture/pkg.git"}))
        self.assertEqual(f.repo_urls, ["git+https://github.com/fixture/pkg.git"])
        self.assertEqual(parse_npm(npm_doc(repository="fixture/pkg")).repo_urls, ["fixture/pkg"])

    def test_security_holding(self):
        doc = npm_doc(versions={"0.0.1-security": {}}, description="security holding package")
        f = parse_npm(doc)
        self.assertEqual(f.state, HELD)
        self.assertTrue(f.exists)

    def test_unpublished(self):
        doc = {"name": "fixture-pkg", "time": {"created": "2024-01-01T00:00:00Z",
                                               "unpublished": {"time": "2024-01-02T00:00:00Z"}}}
        f = parse_npm(doc)
        self.assertEqual(f.state, UNPUBLISHED)
        self.assertFalse(f.exists)

    def test_scoped_url_encoding(self):
        client, opener = fake_client({})
        check_npm(client, "@fixture/pkg")
        self.assertEqual(opener.requests[0].full_url, "https://registry.npmjs.org/@fixture%2Fpkg")


if __name__ == "__main__":
    unittest.main()
