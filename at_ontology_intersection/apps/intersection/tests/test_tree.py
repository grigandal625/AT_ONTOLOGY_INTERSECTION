from django.test import SimpleTestCase

from at_ontology_intersection.apps.intersection.merge import OperationResult
from at_ontology_intersection.apps.intersection.merge import ResultEdge
from at_ontology_intersection.apps.intersection.merge import ResultVertex
from at_ontology_intersection.apps.intersection.merge import build_tree


def _result(vertices, edges, *, mode="hierarchy", hierarchy_id="h"):
    return OperationResult(
        operation="intersection",
        mode=mode,
        hierarchy_relationship_type_id=hierarchy_id if mode == "hierarchy" else None,
        hierarchy_relationship_type_name="Hierarchy" if mode == "hierarchy" else None,
        vertices=vertices,
        edges=edges,
        matches=[],
        tree=None,
        stats={},
        warnings=[],
        vertex_sources={vertex.id: list(vertex.sources) for vertex in vertices},
        edge_sources={edge.id: list(edge.sources) for edge in edges},
    )


def _vertex(vertex_id, label, type_id="type-1", type_name="Type"):
    return ResultVertex(
        id=vertex_id,
        name=vertex_id,
        label=label,
        vertex_type_id=type_id,
        vertex_type_name=type_name,
        metadata=None,
        sources=[],
        similarity=0.0,
    )


def _edge(edge_id, source_id, target_id, type_id="h"):
    return ResultEdge(
        id=edge_id,
        source_id=source_id,
        target_id=target_id,
        relationship_type_id=type_id,
        relationship_type_name="Hierarchy",
        name=edge_id,
        label=None,
        sources=[],
    )


class BuildTreeTests(SimpleTestCase):
    def test_builds_deterministic_hierarchy_forest(self):
        vertices = [
            _vertex("root", "Root"),
            _vertex("child_b", "Child B"),
            _vertex("child_a", "Child A"),
            _vertex("isolated", "Isolated"),
        ]
        edges = [
            _edge("e1", "root", "child_b"),
            _edge("e2", "root", "child_a"),
        ]
        tree, warnings = build_tree(_result(vertices, edges))
        assert warnings == []
        assert [node["id"] for node in tree] == ["isolated", "root"]
        root = next(node for node in tree if node["id"] == "root")
        assert [child["id"] for child in root["children"]] == ["child_a", "child_b"]

    def test_flat_mode_has_no_tree(self):
        tree, warnings = build_tree(_result([_vertex("v", "V")], [], mode="flat"))
        assert tree is None
        assert warnings == []

    def test_multiple_parents_and_cycle_warnings(self):
        vertices = [
            _vertex("p1", "Parent A"),
            _vertex("p2", "Parent B"),
            _vertex("child", "Child"),
            _vertex("a", "Cycle A"),
            _vertex("b", "Cycle B"),
        ]
        edges = [
            _edge("e1", "p1", "child"),
            _edge("e2", "p2", "child"),
            _edge("e3", "a", "b"),
            _edge("e4", "b", "a"),
            _edge("e5", "missing", "child"),
        ]
        tree, warnings = build_tree(_result(vertices, edges))
        assert warnings
        seen = []

        def walk(nodes):
            for node in nodes:
                seen.append(node["id"])
                walk(node["children"])

        walk(tree)
        assert sorted(seen) == sorted(vertex.id for vertex in vertices)
        assert len(seen) == len(set(seen))

    def test_non_hierarchy_edges_are_ignored(self):
        vertices = [_vertex("a", "A"), _vertex("b", "B")]
        edges = [_edge("e1", "a", "b", type_id="other")]
        tree, warnings = build_tree(_result(vertices, edges))
        assert warnings == []
        assert [node["id"] for node in tree] == ["a", "b"]
        assert all(node["children"] == [] for node in tree)
