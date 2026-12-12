"""Hybrid retrieval over the persisted Meridian Vale index."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
import json
import math
import re
import sqlite3
import struct
import subprocess
import tempfile
from pathlib import Path

from meridian_qa.config import EMBEDDING_HELPER, INDEX

STOP = set("a an the are is was were do does did has have can could would will what which who when how why me my i we you it its to of or and for in with as on at by from that much about".split())


def keywords(question):
    tokens = re.findall(r"[a-z0-9]+(?:[-.][a-z0-9]+)*", question.lower())
    return " OR ".join(dict.fromkeys(f'"{t}"' for t in tokens if t not in STOP))


@dataclass(frozen=True)
class SearchQuery:
    text: str
    keyword_text: str
    preferred_files: tuple[str, ...] = ()
    anchors: tuple[str, ...] = ()


class Retriever:
    def __init__(self, path=INDEX):
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            self.meta = dict(db.execute("SELECT key,value FROM metadata"))
            self._rows = {}
            self.vectors = {}
            dim = int(self.meta["dimension"])
            for row in db.execute("SELECT * FROM passages"):
                item = dict(row)
                self.vectors[item["id"]] = struct.unpack(f"<{dim}f", item.pop("vector"))
                self._rows[item["id"]] = item
        self.path = path

    def records(self):
        """Return handbook records for exact lookup and citation."""
        return tuple(row.copy() for row in self._rows.values())

    def coverage(self):
        """Read edition labels and dated statements from the published corpus."""
        editions = set()
        snapshots = []
        placement_cutoffs = []
        for row in self._rows.values():
            if row["academic_year"]:
                editions.add(row["academic_year"])
            text = row["text"]
            for label, dates in (("snapshot", snapshots), ("reporting cutoff", placement_cutoffs)):
                match = re.search(rf"\b{label}: (\d{{1,2}} [A-Za-z]+ \d{{4}})", text, re.I)
                if match:
                    # Handbook dates use English month names.
                    try:
                        dates.append(datetime.strptime(match[1], "%d %B %Y").date())
                    except ValueError:
                        continue
        return {
            "academic_years": sorted(editions),
            "latest_document_snapshot": max(snapshots).isoformat() if snapshots else None,
            "latest_placement_reporting_cutoff": max(placement_cutoffs).isoformat() if placement_cutoffs else None,
        }

    def retrieve(self, queries, k=5):
        """Rank each prepared query and interleave its strongest results."""
        if not queries or any(not query.text.strip() for query in queries) or k < 1:
            raise ValueError("Provide a search query and a positive result limit")
        rankings = self._rank_many(queries)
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
            passage = self._rows[passage_id]
            if passage["kind"] != "text" or not passage["subsection"]:
                continue
            scope = ("file", "page", "section", "subsection")
            for neighbor_id in (passage_id - 1, passage_id + 1):
                neighbor = self._rows.get(neighbor_id)
                if (neighbor and neighbor["kind"] == "text" and neighbor_id not in ids
                        and all(neighbor[key] == passage[key] for key in scope)):
                    ids.append(neighbor_id)
        return [self._rows[i].copy() for i in ids]

    def _rank_many(self, queries):
        cache = Path(tempfile.gettempdir()) / "meridian-swift-cache"
        run = subprocess.run(["swift", "-module-cache-path", str(cache), str(EMBEDDING_HELPER)],
                             input=json.dumps([query.text for query in queries]), text=True, stdout=subprocess.PIPE, check=True)
        batch = json.loads(run.stdout)
        if any(str(batch[key]) != self.meta[key] for key in ("dimension", "revision")):
            raise ValueError("Query embedding model differs from the index. Rebuild the index.")
        ranked = []
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
            for search, vector in zip(queries, batch["vectors"], strict=True):
                norm = math.hypot(*vector)
                if not norm:
                    raise ValueError("Empty query embedding")
                query = [v / norm for v in vector]
                semantic = sorted(self.vectors, key=lambda i: math.sumprod(query, self.vectors[i]), reverse=True)
                match = keywords(search.keyword_text)
                lexical = [r[0] for r in db.execute(
                    "SELECT rowid FROM keywords WHERE keywords MATCH ? ORDER BY rank,rowid LIMIT 60",
                    (match,))] if match else []
                scores = {}
                for ranking in (semantic[:60], lexical):
                    for rank, passage_id in enumerate(ranking, 1):
                        scores[passage_id] = scores.get(passage_id, 0) + 1 / (20 + rank)
                for passage_id in scores:
                    if self._rows[passage_id]["file"].startswith(search.preferred_files):
                        scores[passage_id] += 0.02
                    passage = self._rows[passage_id]["text"]
                    for term in search.anchors:
                        if re.search(r"\b" + re.escape(term) + r"\b", passage, flags=re.I):
                            scores[passage_id] += 0.018
                ranked.append(sorted(scores, key=scores.get, reverse=True))
        return ranked
