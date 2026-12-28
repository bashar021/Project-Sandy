#!/usr/bin/env python3
"""Export Sandy's existing personal knowledge graph as a local HTML visual.

This is read-only. It does not initialize Sandy, mutate SQLite, call Mem0, or
make provider requests. The exported graph contains entity names and edge
metadata; memory text is excluded unless --include-memory-content is explicit.
"""

from __future__ import annotations

import argparse
import html
import json
import sqlite3
from pathlib import Path


def _table_exists(connection: sqlite3.Connection, name: str) -> bool:
    row = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return row is not None


def export_graph(
    database: Path, output: Path, *, include_memory_content: bool = False
) -> dict[str, int | str]:
    uri = f"file:{database.resolve()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        connection.execute("PRAGMA query_only=ON")
        nodes: list[dict[str, object]] = []
        edges: list[dict[str, object]] = []
        known_ids: set[str] = set()

        if _table_exists(connection, "world_entities"):
            rows = connection.execute(
                """
                SELECT entity_id, entity_type, name, description, status,
                       source, temporal_class
                FROM world_entities
                ORDER BY entity_type, name, entity_id
                """
            ).fetchall()
            for entity_id, entity_type, name, description, status, source, temporal in rows:
                known_ids.add(entity_id)
                nodes.append({
                    "id": entity_id,
                    "label": name,
                    "kind": entity_type,
                    "status": status,
                    "source": source,
                    "temporal_class": temporal,
                    "description": description if include_memory_content else "",
                })

        if _table_exists(connection, "world_relationships"):
            rows = connection.execute(
                """
                SELECT relationship_id, source_entity_id, relationship_type,
                       target_entity_id, source
                FROM world_relationships
                ORDER BY relationship_id
                """
            ).fetchall()
            for relationship_id, source_id, relationship_type, target_id, source in rows:
                if source_id in known_ids and target_id in known_ids:
                    edges.append({
                        "id": relationship_id,
                        "source": source_id,
                        "target": target_id,
                        "label": relationship_type,
                        "provenance": source,
                    })

        # Evidence nodes make the relationship provenance visible without
        # turning memory text into a graph authority or exposing it by default.
        if _table_exists(connection, "personal_relationship_metadata"):
            relationship_by_id = {edge["id"]: edge for edge in edges}
            rows = connection.execute(
                """
                SELECT relationship_id, memory_id, source, confidence, qualifier
                FROM personal_relationship_metadata
                WHERE memory_id IS NOT NULL
                ORDER BY relationship_id
                """
            ).fetchall()
            memory_ids: set[str] = set()
            for relationship_id, memory_id, source, confidence, qualifier in rows:
                relationship = relationship_by_id.get(relationship_id)
                if relationship is None:
                    continue
                if memory_id not in memory_ids:
                    memory_ids.add(memory_id)
                    label = f"Memory evidence: {memory_id}"
                    if include_memory_content and _table_exists(connection, "memories"):
                        memory = connection.execute(
                            "SELECT content, sensitivity FROM memories WHERE memory_id=?",
                            (memory_id,),
                        ).fetchone()
                        if memory and memory[1] == "normal":
                            label = f"Memory evidence: {memory[0][:120]}"
                    nodes.append({
                        "id": f"memory:{memory_id}",
                        "label": label,
                        "kind": "memory_evidence",
                        "status": "evidence",
                        "source": source,
                        "temporal_class": qualifier or "",
                    })
                edges.append({
                    "id": f"evidence:{relationship_id}:{memory_id}",
                    "source": f"memory:{memory_id}",
                    "target": relationship["source"],
                    "label": f"evidence ({confidence:.2f})",
                    "provenance": source,
                })

    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {"nodes": nodes, "edges": edges}
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    escaped_title = html.escape(database.name)
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Sandy memory graph — {escaped_title}</title>
<style>
body{{font:14px system-ui,sans-serif;margin:0;background:#10131a;color:#e8edf5}}
header{{padding:14px 20px;background:#1b2230;display:flex;gap:18px;align-items:center}}
svg{{display:block;width:100vw;height:calc(100vh - 64px)}}
.edge{{stroke:#718096;stroke-width:1.5;opacity:.7}} .edge-label{{fill:#aab7cc;font-size:11px}}
.node{{stroke:#f4f7fb;stroke-width:1.5;cursor:pointer}} .label{{fill:#f4f7fb;font-size:12px;pointer-events:none}}
.person{{fill:#5b8def}} .project{{fill:#37b57b}} .memory_evidence{{fill:#a66bdb}} .other{{fill:#e09f3e}}
#details{{position:fixed;right:14px;top:72px;width:280px;padding:12px;background:#1b2230;border:1px solid #39465b;border-radius:8px;display:none}}
</style></head><body><header><strong>Sandy personal knowledge graph</strong><span>Read-only local export · source: {escaped_title}</span></header>
<div id="details"></div><svg id="graph" viewBox="0 0 1200 760"></svg>
<script>const GRAPH={data};
const svg=document.getElementById('graph'), details=document.getElementById('details');
const W=1200,H=760,n=GRAPH.nodes.length||1, pos=new Map();
GRAPH.nodes.forEach((node,i)=>{{const a=(i/n)*Math.PI*2-Math.PI/2;pos.set(node.id,{{x:W/2+Math.cos(a)*Math.min(420,80+n*12),y:H/2+Math.sin(a)*Math.min(260,50+n*8)}})}});
const esc=s=>String(s??'').replace(/[&<>\"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}}[c]));
GRAPH.edges.forEach(e=>{{const a=pos.get(e.source),b=pos.get(e.target);if(!a||!b)return;const line=document.createElementNS('http://www.w3.org/2000/svg','line');line.setAttribute('x1',a.x);line.setAttribute('y1',a.y);line.setAttribute('x2',b.x);line.setAttribute('y2',b.y);line.setAttribute('class','edge');svg.appendChild(line);}});
GRAPH.nodes.forEach(node=>{{const p=pos.get(node.id),g=document.createElementNS('http://www.w3.org/2000/svg','g'),c=document.createElementNS('http://www.w3.org/2000/svg','circle'),t=document.createElementNS('http://www.w3.org/2000/svg','text');c.setAttribute('cx',p.x);c.setAttribute('cy',p.y);c.setAttribute('r',node.kind==='memory_evidence'?16:22);c.setAttribute('class','node '+(['person','project','memory_evidence'].includes(node.kind)?node.kind:'other'));t.setAttribute('x',p.x+26);t.setAttribute('y',p.y+4);t.setAttribute('class','label');t.textContent=node.label;g.append(c,t);g.onclick=()=>{{details.style.display='block';details.innerHTML='<b>'+esc(node.label)+'</b><br>Type: '+esc(node.kind)+'<br>Status: '+esc(node.status)+'<br>Source: '+esc(node.source)+'<br>Temporal: '+esc(node.temporal_class);}};svg.appendChild(g);}});
</script></body></html>"""
    output.write_text(document, encoding="utf-8")
    return {"status": "PASS", "database": str(database), "output": str(output), "nodes": len(nodes), "edges": len(edges)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--include-memory-content", action="store_true")
    args = parser.parse_args()
    if not args.database.exists():
        parser.error(f"database does not exist: {args.database}")
    print(json.dumps(export_graph(args.database, args.output, include_memory_content=args.include_memory_content), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
