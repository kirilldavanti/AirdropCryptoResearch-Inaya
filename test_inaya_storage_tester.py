import hashlib
import tempfile
import unittest
import shutil
import json
import struct
import zlib
from pathlib import Path
from research import inaya_storage_tester as m

class StorageTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)/"InayaTest";self.root.mkdir()
        self.d=Path(t.name)/"reports";self.d.mkdir()
        (self.root/"test001.txt").write_bytes(b"synthetic text")
        (self.root/"test002.json").write_bytes(b'{"sample":2}')
        (self.root/"test003.csv").write_bytes(b"ID,Type\n3,CSV\n")
    def test_hash(self):
        self.assertEqual(m.metric(self.root/"test001.txt")["sha256"],hashlib.sha256(b"synthetic text").hexdigest())
    def test_init(self):
        self.assertEqual(len(m.init(self.d,self.root)["added"]),3)
        self.assertEqual(m.load(self.d)["cases"]["ACR-INAYA-001"]["baseline_stage"],"POST_UPLOAD_LOCAL")
    def test_init_repeat_preserves(self):
        m.init(self.d,self.root);before=m.load(self.d)
        (self.root/"test001.txt").write_bytes(b"changed")
        self.assertEqual(len(m.init(self.d,self.root)["already_registered"]),3)
        self.assertEqual(m.load(self.d),before)
    def test_missing(self):
        (self.root/"test002.json").unlink()
        self.assertIn("ACR-INAYA-002",m.init(self.d,self.root)["missing"])
    def test_new_fixture(self):
        x=m.prepare(self.d,self.root)
        self.assertEqual(x["case"],"ACR-INAYA-004")
        self.assertEqual((self.root/x["file"]).read_bytes(),m.NEW_PAYLOAD)
        self.assertEqual(m.load(self.d)["cases"][x["case"]]["baseline_stage"],"PRE_UPLOAD_LOCAL")
    def test_xml_and_png(self):
        import xml.etree.ElementTree as ET
        a=m.prepare(self.d,self.root,"ACR-INAYA-005")
        self.assertEqual(ET.parse(self.root/a["file"]).getroot().tag,"storageTest")
        b=m.prepare(self.d,self.root,"ACR-INAYA-006")
        data=(self.root/b["file"]).read_bytes()
        self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
        self.assertEqual(zlib.decompress(data[41:-16]),b"\x00\xff\x00\x00\x00\xff\x00\x00\x00\x00\xff\xff\xff\xff")
    def test_no_overwrite(self):
        p=self.root/"test004_unicode.txt";p.write_bytes(b"mine")
        with self.assertRaises(ValueError):m.prepare(self.d,self.root)
        self.assertEqual(p.read_bytes(),b"mine")
    def test_record_upload(self):
        m.init(self.d,self.root)
        x=m.record_upload(self.d,"ACR-INAYA-001","10.25")
        self.assertEqual(x["upload_seconds_manual"],"10.25")
        with self.assertRaises(ValueError):m.record_upload(self.d,"ACR-INAYA-001")
    def test_match(self):
        m.init(self.d,self.root);p=self.root/"recovered.txt";shutil.copyfile(self.root/"test001.txt",p)
        x=m.verify(self.d,self.root,"ACR-INAYA-001",p,"5")
        self.assertEqual(x["result"],"MATCH")
        self.assertFalse(x["remote_provenance_verified"])
    def test_mismatch(self):
        m.init(self.d,self.root);p=self.root/"recovered.txt";p.write_bytes(b"different")
        self.assertEqual(m.verify(self.d,self.root,"ACR-INAYA-001",p)["result"],"MISMATCH")
    def test_reject_original(self):
        m.init(self.d,self.root)
        with self.assertRaises(ValueError):m.verify(self.d,self.root,"ACR-INAYA-001",self.root/"test001.txt")
    def test_report_not_tested(self):
        m.init(self.d,self.root)
        r=m.report(self.d);self.assertEqual(r["byte_matches"],0)
        self.assertEqual(r["cases"][0]["last_check"],"NOT_TESTED")
    def test_reward(self):
        x=m.observe(self.d,3,"0.03");self.assertFalse(x["mainnet_verified"])
        self.assertEqual(m.report(self.d)["latest_reward_observation"]["estimated_inaya"],"0.03")
    def test_cap(self):
        self.assertEqual(m.validate_reward(31,"0.30"),"0.30")
        with self.assertRaises(ValueError):m.validate_reward(31,"0.31")
    def test_reward_mismatch(self):
        with self.assertRaises(ValueError):m.observe(self.d,3,"0.04")
    def test_bad_duration(self):
        for v in ("NaN","-1",True,"999999"):
            with self.subTest(v=v), self.assertRaises(ValueError):m.seconds(v)
    def test_lock(self):
        m.manifest_path(self.d).with_suffix(".lock").touch()
        with self.assertRaises(FileExistsError):m.init(self.d,self.root)
    def test_bad_manifest(self):
        m.manifest_path(self.d).write_text("{}")
        with self.assertRaises(ValueError):m.load(self.d)
    def test_persistence(self):
        m.init(self.d,self.root);m.observe(self.d,3,"0.03");d=m.report(self.d)
        jp,cp,mp=m.persist(self.d,d)
        self.assertEqual(json.loads(jp.read_text())["version"],"2.5.2")
        self.assertIn("NOT_TESTED",cp.read_text(encoding="utf-8-sig"))
        self.assertIn("Matching samples: 0",mp.read_text(encoding="utf-8"))
        self.assertFalse(d["automatic_transactions"])
    def test_max_size(self):
        p=self.root/"recovered.bin"
        with p.open("wb") as f:f.truncate(m.MAX_FILE+1)
        with self.assertRaises(ValueError):m.metric(p)

if __name__=="__main__":unittest.main()
