"""Hybrid retrieval over the persisted Meridian Vale index."""
from contextlib import closing
import json
import math
import re
import sqlite3
import struct
import subprocess
import tempfile
from pathlib import Path

from app.config import EMBEDDING_HELPER, INDEX
from app.services.vocabulary import interpret_text
from app.services.intent import handbooks

STOP = set("a an the are is was were do does did has have can could would will what which who when how why me my i we you it its to of or and for in with as on at by from that much about".split())


def keywords(question):
    tokens = re.findall(r"[a-z0-9]+(?:[-.][a-z0-9]+)*", question.lower())
    return " OR ".join(dict.fromkeys(f'"{t}"' for t in tokens if t not in STOP))


class Retriever:
    def __init__(self, path=INDEX):
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            self.meta = dict(db.execute("SELECT key,value FROM metadata"))
            self.rows = {}
            self.vectors = {}
            dim = int(self.meta["dimension"])
            for row in db.execute("SELECT * FROM passages"):
                item = dict(row)
                self.vectors[item["id"]] = struct.unpack(f"<{dim}f", item.pop("vector"))
                self.rows[item["id"]] = item
        self.path = path

    def retrieve(self, question, k=5, *, context=None):
        if not question.strip() or k < 1:
            raise ValueError("Provide a question and a positive result limit")
        queries = [question]
        if context and context != question:
            queries.append(f"{question}\nFull request: {context}")
        rankings = self.rank_many(queries)
        ids = []
        for group in zip(*rankings):
            for passage_id in group:
                if passage_id not in ids:
                    ids.append(passage_id)
                if len(ids) >= k:
                    break
            if len(ids) >= k:
                break

        # Expand only adjacent text within the same named subsection and page.
        for passage_id in tuple(ids):
            passage = self.rows[passage_id]
            if passage["kind"] != "text" or not passage["subsection"]:
                continue
            scope = ("file", "page", "section", "subsection")
            for neighbor_id in (passage_id - 1, passage_id + 1):
                neighbor = self.rows.get(neighbor_id)
                if (neighbor and neighbor["kind"] == "text" and neighbor_id not in ids
                        and all(neighbor[key] == passage[key] for key in scope)):
                    ids.append(neighbor_id)
        return [self.rows[i] for i in ids]

    def rank_many(self, questions):
        cache = Path(tempfile.gettempdir()) / "meridian-swift-cache"
        run = subprocess.run(["swift", "-module-cache-path", str(cache), str(EMBEDDING_HELPER)],
                             input=json.dumps([interpret_text(q) for q in questions]), text=True, stdout=subprocess.PIPE, check=True)
        batch = json.loads(run.stdout)
        if any(str(batch[key]) != self.meta[key] for key in ("dimension", "revision")):
            raise ValueError("Query embedding model differs from the index. Rebuild the index.")
        ranked = []
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
            for question, vector in zip(questions, batch["vectors"], strict=True):
                norm = math.hypot(*vector)
                if not norm:
                    raise ValueError("Empty query embedding")
                query = [v / norm for v in vector]
                semantic = sorted(self.vectors, key=lambda i: math.sumprod(query, self.vectors[i]), reverse=True)
                match = keywords(question + " " + interpret_text(question))
                lexical = [r[0] for r in db.execute(
                    "SELECT rowid FROM keywords WHERE keywords MATCH ? ORDER BY rank,rowid LIMIT 60",
                    (match,))] if match else []
                scores = {}
                for ranking in (semantic[:60], lexical):
                    for rank, passage_id in enumerate(ranking, 1):
                        scores[passage_id] = scores.get(passage_id, 0) + 1 / (20 + rank)
                # Degree names, branch codes and cohort years disambiguate similar rows.
                anchors = re.findall(r"\b(?:B\.Tech|M\.Tech|PhD|20\d{2}|CSE|ECE|VLSI|FPGA|BT-[A-Z]+|MT-[A-Z-]+)\b",
                                     question, flags=re.I)
                head = re.search(r"\bhead of ([a-z ]+? engineering)\b", interpret_text(question), re.I)
                if head:
                    anchors.append(head[0])
                preferred = handbooks(interpret_text(question))
                for passage_id in scores:
                    if any(self.rows[passage_id]["file"].startswith("Meridian_Vale_" + name)
                           for name in preferred):
                        scores[passage_id] += 0.02
                    passage = self.rows[passage_id]["text"]
                    for term in set(t.lower() for t in anchors):
                        if re.search(r"\b" + re.escape(term) + r"\b", passage, flags=re.I):
                            scores[passage_id] += 0.018
                ranked.append(sorted(scores, key=scores.get, reverse=True))
        return ranked
