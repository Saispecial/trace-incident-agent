import json
import sqlite3
import tempfile
import threading
import unittest
from urllib.request import urlopen
from pathlib import Path
from live import snapshot
from agent import investigate
from demo import HTTPServer, Handler


class Interfaces(unittest.TestCase):
    def test_read_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"demo.db"
            db = sqlite3.connect(path)
            db.executescript("""
            CREATE TABLE samples(minute,node,value);
            CREATE TABLE edges(child,parent);
            CREATE TABLE events(minute,node,kind,domain,source);
            INSERT INTO samples VALUES(1,'a',50),(2,'a',52),(3,'a',50),(4,'a',49),(5,'a',51),(6,'a',1);
            INSERT INTO events VALUES(3,'a','change','access','audit'),(5,'a','error','access','log');
            """)
            db.close()
            before = path.read_bytes()
            self.assertEqual(investigate(snapshot(path,"a"))["root"]["domain"],"access")
            self.assertEqual(before, path.read_bytes())

    def test_console(self):
        with HTTPServer(("127.0.0.1",0),Handler) as server:
            worker = threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}"
                raw = urlopen(url+"/sample").read()
                self.assertEqual(json.load(urlopen(url+"/inspect",raw))["root"]["node"],"N3")
            finally:
                server.shutdown()
                worker.join()
