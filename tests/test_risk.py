import unittest

from slopsquat_watch.registries import parse_npm, parse_pypi, Facts, ABSENT, UNPUBLISHED
from slopsquat_watch.risk import assess, needs_review, parse_repo_url, repo_matches_name
from tests.helpers import npm_doc, pypi_doc

NOW = "2026-12-07T06:00:00Z"
OLD = "2019-01-01T00:00:00.000Z"
RECENT = "2026-12-01T00:00:00.000Z"


def codes(flags):
    return sorted(f["code"] for f in flags)


class TestFlagsFire(unittest.TestCase):
    def test_npm_postinstall(self):
        f = parse_npm(npm_doc(created=OLD, versions={"1.0.0": {"scripts": {"postinstall": "node x.js"}}}))
        flags = assess("npm", "fixture-pkg", f, NOW)
        self.assertIn("NPM_INSTALL_SCRIPT", codes(flags))
        self.assertTrue(needs_review(flags))
        ev = next(x for x in flags if x["code"] == "NPM_INSTALL_SCRIPT")["evidence"]
        self.assertEqual(ev["hooks"], ["postinstall"])
        self.assertNotIn("node x.js", str(ev))  # script body is never published

    def test_each_install_hook(self):
        for hook in ("preinstall", "install", "postinstall"):
            f = parse_npm(npm_doc(created=OLD, versions={"1.0.0": {"scripts": {hook: "x"}}}))
            self.assertIn("NPM_INSTALL_SCRIPT", codes(assess("npm", "fixture-pkg", f, NOW)), hook)

    def test_native_build(self):
        f = parse_npm(npm_doc(created=OLD, versions={"1.0.0": {"gypfile": True}}))
        self.assertIn("NPM_NATIVE_BUILD", codes(assess("npm", "fixture-pkg", f, NOW)))

    def test_new_package(self):
        f = parse_npm(npm_doc(created=RECENT))
        flags = assess("npm", "fixture-pkg", f, NOW)
        self.assertIn("NEW_PACKAGE", codes(flags))
        self.assertEqual(next(x for x in flags if x["code"] == "NEW_PACKAGE")["evidence"]["age_days"], 6)

    def test_new_publisher(self):
        f = parse_npm(npm_doc(created=OLD, maintainers=("solo",)))
        flags = assess("npm", "fixture-pkg", f, NOW, maintainer_package_counts={"solo": 1})
        self.assertIn("NEW_PUBLISHER", codes(flags))

    def test_pypi_sdist_only(self):
        f = parse_pypi(pypi_doc(dist_types=("sdist",)))
        self.assertIn("PYPI_SDIST_ONLY", codes(assess("pypi", "fixture-pkg", f, NOW)))

    def test_description_clone(self):
        desc = "HTTP for Humans, a friendly request library"
        ref = {"http for humans a friendly request library": {"popular-lib"}}
        f = parse_pypi(pypi_doc(summary=desc + "!"))
        flags = assess("pypi", "fixture-pkg", f, NOW, reference_descriptions=ref)
        self.assertIn("DESCRIPTION_CLONE", codes(flags))
        self.assertTrue(needs_review(flags))

    def test_repo_mismatch(self):
        f = parse_npm(npm_doc(created=OLD, repository="https://github.com/bigcorp/famous-framework"))
        self.assertIn("REPO_MISMATCH", codes(assess("npm", "fixture-pkg", f, NOW)))

    def test_empty_metadata(self):
        f = parse_npm(npm_doc(created=OLD, description=""))
        self.assertIn("EMPTY_METADATA", codes(assess("npm", "fixture-pkg", f, NOW)))

    def test_two_mediums_need_review(self):
        f = parse_pypi(pypi_doc(dist_types=("sdist",), releases={
            "0.1": [{"upload_time_iso_8601": RECENT, "packagetype": "sdist"}]}))
        flags = assess("pypi", "fixture-pkg", f, NOW)
        self.assertEqual(codes(flags), ["NEW_PACKAGE", "PYPI_SDIST_ONLY"])
        self.assertTrue(needs_review(flags))


class TestMustNotFlag(unittest.TestCase):
    def test_benign_npm_scripts(self):
        scripts = {"test": "jest", "build": "tsc", "prepare": "husky install", "prepublishOnly": "npm test",
                   "start": "node .", "lint": "eslint ."}
        f = parse_npm(npm_doc(created=OLD, versions={"1.0.0": {"scripts": scripts}},
                              repository="https://github.com/fixture/fixture-pkg"))
        self.assertEqual(assess("npm", "fixture-pkg", f, NOW), [])

    def test_established_package_is_clean(self):
        f = parse_pypi(pypi_doc(project_urls={"Source": "https://github.com/fixture-org/fixture-pkg"}))
        self.assertEqual(assess("pypi", "fixture-pkg", f, NOW), [])

    def test_wheel_present_not_sdist_only(self):
        f = parse_pypi(pypi_doc(dist_types=("sdist", "bdist_wheel")))
        self.assertNotIn("PYPI_SDIST_ONLY", codes(assess("pypi", "fixture-pkg", f, NOW)))

    def test_security_holding_only_info(self):
        f = parse_npm(npm_doc(created=RECENT, versions={"0.0.1-security": {}}, description="security holding package"))
        flags = assess("npm", "fixture-pkg", f, NOW)
        self.assertEqual(codes(flags), ["REGISTRY_HELD"])
        self.assertFalse(needs_review(flags))

    def test_absent_and_unpublished_get_nothing(self):
        self.assertEqual(assess("npm", "fixture-pkg", Facts(state=ABSENT, http_status=404), NOW), [])
        self.assertEqual(assess("npm", "fixture-pkg", Facts(state=UNPUBLISHED, http_status=200), NOW), [])

    def test_gypfile_with_install_script_not_double_counted(self):
        f = parse_npm(npm_doc(created=OLD, versions={"1.0.0": {"gypfile": True, "scripts": {"install": "node-gyp rebuild"}}}))
        self.assertEqual(codes(assess("npm", "fixture-pkg", f, NOW)), ["NPM_INSTALL_SCRIPT"])

    def test_established_publisher_not_new(self):
        f = parse_npm(npm_doc(created=OLD, maintainers=("veteran", "solo")))
        flags = assess("npm", "fixture-pkg", f, NOW, maintainer_package_counts={"veteran": 40, "solo": 1})
        self.assertNotIn("NEW_PUBLISHER", codes(flags))

    def test_unknown_publisher_count_not_flagged(self):
        f = parse_npm(npm_doc(created=OLD, maintainers=("ghost",)))
        flags = assess("npm", "fixture-pkg", f, NOW, maintainer_package_counts={"ghost": None})
        self.assertNotIn("NEW_PUBLISHER", codes(flags))

    def test_short_generic_description_not_clone(self):
        ref = {"a package": {"popular-lib"}}
        f = parse_pypi(pypi_doc(summary="A package"))
        self.assertNotIn("DESCRIPTION_CLONE", codes(assess("pypi", "fixture-pkg", f, NOW, reference_descriptions=ref)))

    def test_own_description_not_clone(self):
        desc = "fixture package that does a specific useful thing"
        ref = {desc: {"fixture-pkg"}}
        f = parse_pypi(pypi_doc(summary=desc))
        self.assertNotIn("DESCRIPTION_CLONE", codes(assess("pypi", "Fixture_Pkg", f, NOW, reference_descriptions=ref)))

    def test_repo_name_variants_match(self):
        cases = [
            ("fixture-pkg", "https://github.com/someone/fixture-pkg"),
            ("fixture-pkg", "https://github.com/someone/fixture_pkg.git"),
            ("fixture-pkg", "git+ssh://git@github.com/someone/py-fixture-pkg.git"),
            ("fixture-pkg", "git@github.com:someone/fixture-pkg-python.git"),
            ("fixture-pkg", "https://github.com/fixture-pkg/core"),        # owner is the project
            ("@fixture/core", "https://github.com/fixture/fixture"),        # monorepo under scope
            ("fixture-pkg-cli", "https://github.com/someone/fixture-pkg"),  # sub-package of repo
            ("fixture-pkg", "github:someone/fixture-pkg"),
        ]
        for name, url in cases:
            host, owner, repo = parse_repo_url(url)
            self.assertTrue(repo_matches_name(name, owner, repo), (name, url))

    def test_non_code_host_ignored(self):
        self.assertIsNone(parse_repo_url("https://fixture.example/docs"))
        f = parse_npm(npm_doc(created=OLD, repository="https://fixture.example/home"))
        self.assertNotIn("REPO_MISMATCH", codes(assess("npm", "fixture-pkg", f, NOW)))


if __name__ == "__main__":
    unittest.main()
