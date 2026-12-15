"""Encrypted snapshot integrity, migration, failed write, and exclusive writer tests."""
import tempfile,unittest,sqlite3,hashlib
from pathlib import Path
from unittest.mock import patch
from encrypted_store import EncryptedDB,StorageError,MAGIC
from runtime import Runtime,Store
from runtime_test import finish

PASSWORD="synthetic-encryption-fixture-passphrase"
SENTINEL="synthetic-sensitive-run-824c5d"
class EncryptionTests(unittest.TestCase):
    def test_ciphertext_restart_wrong_password_tamper_and_lock(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"runs.aqdb"
            db=EncryptedDB(path,PASSWORD)
            try:
                with db:
                    db.execute("CREATE TABLE sample (record TEXT)")
                    db.execute("INSERT INTO sample VALUES (?)",(SENTINEL,))
                raw=path.read_bytes()
                self.assertTrue(raw.startswith(MAGIC))
                self.assertNotIn(b"SQLite format 3",raw)
                self.assertNotIn(SENTINEL.encode(),raw)
                self.assertFalse(any(path.parent.glob("*-journal")))
                self.assertFalse(any(path.parent.glob("*-wal")))
                with self.assertRaises((OSError,StorageError)):EncryptedDB(path,PASSWORD)
                with db:db.execute("UPDATE sample SET record=?",(SENTINEL,))
                self.assertNotEqual(raw,path.read_bytes()) # fresh nonce per committed update
            finally:db.close()
            restored=EncryptedDB(path,PASSWORD)
            try:self.assertEqual(restored.execute("SELECT record FROM sample").fetchone()[0],SENTINEL)
            finally:restored.close()
            original=path.read_bytes()
            with self.assertRaises(StorageError):EncryptedDB(path,"wrong-password-at-least-16")
            self.assertEqual(path.read_bytes(),original)
            path.write_bytes(original[:-1]+bytes([original[-1]^1]))
            altered=path.read_bytes()
            with self.assertRaises(StorageError):EncryptedDB(path,PASSWORD)
            self.assertEqual(path.read_bytes(),altered)
    def test_failed_checkpoint_preserves_last_durable_state(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"runs.aqdb";db=EncryptedDB(path,PASSWORD)
            try:
                with db:
                    db.execute("CREATE TABLE sample (record TEXT)")
                    db.execute("INSERT INTO sample VALUES ('old')")
                old=path.read_bytes()
                with patch.object(db,"_replace",side_effect=OSError("disk full")):
                    with self.assertRaises(OSError):
                        with db:db.execute("UPDATE sample SET record='new'")
                self.assertEqual(path.read_bytes(),old)
                with self.assertRaises(StorageError):db.execute("SELECT * FROM sample")
            finally:db.close()
            restored=EncryptedDB(path,PASSWORD)
            try:self.assertEqual(restored.execute("SELECT record FROM sample").fetchone()[0],"old")
            finally:restored.close()
    def test_migrate_legacy_preserves_original_and_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"runs.aqdb";legacy=Path(folder)/"runs.db"
            rt=Runtime(Store(legacy))
            try:
                run=finish(rt,rt.start("calculate: 7*8","Aqua"))
                with rt.store.db:
                    rt.store.db.execute("CREATE TABLE device_sessions (digest TEXT PRIMARY KEY, expiry REAL, host TEXT)")
                    rt.store.db.execute("INSERT INTO device_sessions VALUES (?,?,?)",("a"*64,123456.0,"localhost:3743"))
            finally:rt.pool.shutdown();rt.store.db.close()
            old=legacy.read_bytes()
            db=EncryptedDB(path,PASSWORD,legacy=legacy)
            try:
                self.assertEqual(Store(":memory:",db=db).get(run["id"])["state"],"complete")
                self.assertEqual(db.execute("SELECT digest FROM device_sessions").fetchone()[0],"a"*64)
                self.assertNotIn(run["id"].encode(),path.read_bytes())
            finally:db.close()
            self.assertEqual(legacy.read_bytes(),old)
            with self.assertRaises(StorageError):EncryptedDB(path,PASSWORD,legacy=legacy)
            restored=EncryptedDB(path,PASSWORD)
            try:self.assertEqual(Store(":memory:",db=restored).get(run["id"])["id"],run["id"])
            finally:restored.close()
