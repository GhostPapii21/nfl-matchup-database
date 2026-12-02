import gzip
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from export_snapshot import build, digest

class ExportTests(unittest.TestCase):
    def test_redaction_consistency_and_change_detection(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'private.sqlite';out=root/'public'
            with sqlite3.connect(source) as db:
                db.execute('CREATE TABLE games(game_id,date,status,data)')
                db.execute('INSERT INTO games VALUES (?,?,?,?)',('1','2026-10-25','final',json.dumps({'path':'/Users/example/private/raw.json','stat':42})))
            before=digest(source)
            result=build(source,out)
            self.assertEqual(result['status'],'READY_TO_PUBLISH')
            self.assertEqual(before,digest(source))
            with gzip.open(out/'nfl_matchups.sqlite.gz','rb') as f:
                restored=root/'restored.sqlite';restored.write_bytes(f.read())
            with sqlite3.connect(restored) as db:
                payload=json.loads(db.execute('SELECT data FROM games').fetchone()[0])
                self.assertEqual(payload,{'path':'[local-path-removed]','stat':42})
            self.assertEqual(build(source,out)['status'],'UNCHANGED')
            (out/'nfl_matchups.sqlite.gz').write_bytes(b'corrupt')
            self.assertEqual(build(source,out)['status'],'READY_TO_PUBLISH')
            with sqlite3.connect(source) as db:db.execute("UPDATE games SET status='corrected'")
            self.assertEqual(build(source,out)['status'],'READY_TO_PUBLISH')

    def test_block_unknown_tables_and_credentials(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'private.sqlite';out=root/'public'
            with sqlite3.connect(source) as db:db.execute('CREATE TABLE secrets(value)')
            with self.assertRaisesRegex(ValueError,'Unexpected'):build(source,out)
            self.assertFalse((out/'manifest.json').exists())
            with sqlite3.connect(source) as db:
                db.execute('DROP TABLE secrets');db.execute('CREATE TABLE games(game_id,date,status,data)')
                db.execute('INSERT INTO games VALUES (?,?,?,?)',('1','2026-10-25','final','ghp_'+'a'*30))
            with self.assertRaisesRegex(ValueError,'Credential'):build(source,out)
            self.assertFalse((out/'nfl_matchups.sqlite.gz').exists())

    def test_audited_evidence_tables_export_with_private_paths_removed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'private.sqlite';out=root/'public'
            with sqlite3.connect(source) as db:
                db.executescript('''
                    CREATE TABLE games(game_id TEXT PRIMARY KEY,date TEXT,status TEXT);
                    CREATE TABLE audited_concurrent_roster_versions(
                        version_id TEXT PRIMARY KEY,source_database_sha256 TEXT,
                        previous_row TEXT,current_source_row TEXT,columns_json TEXT);
                    CREATE TABLE audited_source_versions(
                        game_id TEXT,sha256 TEXT,retrieved_at TEXT,source_url TEXT,raw_path TEXT,
                        PRIMARY KEY(game_id,sha256));
                    CREATE TABLE official_gamebook_observations(
                        observation_id TEXT PRIMARY KEY,game_id TEXT,game_date TEXT,data TEXT);
                ''')
                db.execute('INSERT INTO games VALUES (?,?,?)',('g1','2026-11-15','final'))
                db.execute('INSERT INTO audited_concurrent_roster_versions VALUES (?,?,?,?,?)',
                           ('v1','a'*64,'[]','[]','[]'))
                db.execute('INSERT INTO audited_source_versions VALUES (?,?,?,?,?)',
                           ('g1','b'*64,'2026-11-16T00:00:00+00:00',
                            'https://example.org/public-source','raw/audited-refresh/source.json'))
                db.execute('INSERT INTO official_gamebook_observations VALUES (?,?,?,?)',
                           ('o1','g1','2026-11-15',
                            json.dumps({'source_url':'https://example.org/gamebook',
                                        'local_note':'/Users/private/evidence.pdf'})))
            before=digest(source)
            result=build(source,out)
            self.assertEqual(result['status'],'READY_TO_PUBLISH')
            self.assertEqual(before,digest(source))
            with gzip.open(out/'nfl_matchups.sqlite.gz','rb') as f:
                restored=root/'restored.sqlite';restored.write_bytes(f.read())
            with sqlite3.connect(restored) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM audited_concurrent_roster_versions').fetchone()[0],1)
                source_row=db.execute('SELECT raw_path FROM audited_source_versions').fetchone()
                self.assertEqual(source_row,('',))
                data=json.loads(db.execute('SELECT data FROM official_gamebook_observations').fetchone()[0])
                self.assertEqual(data['local_note'],'[local-path-removed]')
                self.assertEqual(data['source_url'],'https://example.org/gamebook')
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')

if __name__=='__main__':unittest.main()
