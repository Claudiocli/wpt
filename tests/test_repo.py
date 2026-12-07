"""The Kodi repository in repo/ must match the add-on sources.

If this fails: run  python3 tools/build_repo.py  and commit repo/.
"""
import hashlib
import os
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.join(ROOT, "repo")
ADDONS = ["plugin.video.worldtv", "repository.worldtv"]


def test_repo_is_up_to_date():
    with open(os.path.join(REPO, "addons.xml"), "rb") as handle:
        data = handle.read()
    with open(os.path.join(REPO, "addons.xml.md5"), encoding="utf-8") as handle:
        assert handle.read().strip() == hashlib.md5(data).hexdigest()
    published = dict((a.get("id"), a.get("version")) for a in ET.fromstring(data))
    for folder in ADDONS:
        source = ET.parse(os.path.join(ROOT, folder, "addon.xml")).getroot()
        addon_id, version = source.get("id"), source.get("version")
        assert published.get(addon_id) == version, "run tools/build_repo.py"
        zip_path = os.path.join(REPO, addon_id, "%s-%s.zip" % (addon_id, version))
        with open(zip_path, "rb") as handle, open(zip_path + ".sha256", encoding="ascii") as digest:
            assert hashlib.sha256(handle.read()).hexdigest() == digest.read().strip()
        names = zipfile.ZipFile(zip_path).namelist()
        assert "%s/addon.xml" % addon_id in names
        # the zipped code must be the current code
        for name in names:
            src = os.path.join(ROOT, folder, name.split("/", 1)[1])
            with open(src, "rb") as handle:
                assert zipfile.ZipFile(zip_path).read(name) == handle.read(), "run tools/build_repo.py (%s)" % name


def test_repository_points_to_this_repo():
    root = ET.parse(os.path.join(ROOT, "repository.worldtv", "addon.xml")).getroot()
    datadir = root.find(".//datadir").text
    assert datadir.endswith("/repo/")
    assert root.find(".//info").text == datadir + "addons.xml"
