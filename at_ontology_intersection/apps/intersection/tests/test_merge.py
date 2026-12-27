from django.test import SimpleTestCase

from at_ontology_intersection.apps.intersection.graph_loader import LoadedOntology
from at_ontology_intersection.apps.intersection.graph_loader import RelationshipRecord
from at_ontology_intersection.apps.intersection.graph_loader import VertexRecord
from at_ontology_intersection.apps.intersection.merge import build_tree
from at_ontology_intersection.apps.intersection.merge import find_exact_matches
from at_ontology_intersection.apps.intersection.merge import run_intersection
from at_ontology_intersection.apps.intersection.service import EffectiveModelSettings
from at_ontology_similarity import GraphEdge
from at_ontology_similarity import GraphVertex
from at_ontology_similarity import OntologyGraph


def _loaded(ontology_id, vertices, relationships=None, *, hierarchy_type_id=None):
    records = {}
    graph_vertices = {}
    for item in vertices:
        record = VertexRecord(
            id=item["id"],
            name=item["name"],
            label=item.get("label", item["name"]),
            type_id=item.get("type_id", "type-1"),
            type_name=item.get("type_name", "Type"),
            metadata=item.get("metadata"),
        )
        records[record.id] = record
        graph_vertices[record.id] = GraphVertex(
            id=record.id,
            label=record.label,
            name=record.name,
            vertex_type=record.type_id,
            profile_text=item.get("profile_text"),
        )
    relationship_records = {}
    graph_edges = []
    for item in relationships or []:
        record = RelationshipRecord(
            id=item["id"],
            source_id=item["source"],
            target_id=item["target"],
            type_id=item.get("type_id", "rel-1"),
            type_name=item.get("type_name", "Rel"),
            name=item.get("name", item["id"]),
            label=item.get("label"),
        )
        relationship_records[record.id] = record
        graph_edges.append(
            GraphEdge(
                id=record.id,
                source_id=record.source_id,
                target_id=record.target_id,
                relationship_type=record.type_id,
                label=record.label,
            )
        )
    return LoadedOntology(
        ontology_id=ontology_id,
        ontology_name=ontology_id,
        graph=OntologyGraph(
            vertices=graph_vertices,
            edges=graph_edges,
            hierarchy_relationship_type=hierarchy_type_id,
        ),
        vertices=records,
        relationships=relationship_records,
        imports_ids=[],
    )


def _settings(hierarchy_id=None, hierarchy_name=None):
    return EffectiveModelSettings(
        ontology_model_name="test-model",
        vertex_type_ids=["type-1"],
        relationship_type_ids=["rel-1"],
        hierarchy_relationship_type_id=hierarchy_id,
        hierarchy_relationship_type_name=hierarchy_name,
        effective_relationship_type_ids=[
            value for value in ["rel-1", hierarchy_id] if value
        ],
        mode="hierarchy" if hierarchy_id else "flat",
    )


def _intersection_pair():
    loaded_a = _loaded(
        "ontology-a",
        [
            {"id": "a1", "name": "a1", "label": "Common one"},
            {"id": "a2", "name": "a2", "label": "Common two"},
            {"id": "a3", "name": "a3", "label": "Only A"},
        ],
        [
            {"id": "ae1", "source": "a1", "target": "a2", "type_id": "rel-1"},
            {"id": "ae2", "source": "a2", "target": "a1", "type_id": "rel-1"},
            {"id": "ae3", "source": "a1", "target": "a3", "type_id": "rel-1"},
        ],
    )
    loaded_b = _loaded(
        "ontology-b",
        [
            {"id": "b1", "name": "b1", "label": "Common one"},
            {"id": "b2", "name": "b2", "label": "Common two"},
            {"id": "b3", "name": "b3", "label": "Only B"},
        ],
        [
            {"id": "be1", "source": "b1", "target": "b2", "type_id": "rel-1"},
            {"id": "be2", "source": "b1", "target": "b3", "type_id": "rel-1"},
        ],
    )
    return loaded_a, loaded_b


class ExactMatchTests(SimpleTestCase):
    def test_legacy_match_requires_same_type(self):
        loaded_a = _loaded(
            "a",
            [
                {
                    "id": "a1",
                    "name": "a1",
                    "label": "Alpha",
                    "type_id": "type-1",
                    "metadata": {"legacy_db_id": 7},
                }
            ],
        )
        loaded_b = _loaded(
            "b",
            [
                {
                    "id": "b1",
                    "name": "b1",
                    "label": "Omega",
                    "type_id": "type-2",
                    "metadata": {"legacy_db_id": 7},
                }
            ],
        )
        assert find_exact_matches(loaded_a, loaded_b) == []

    def test_legacy_and_label_matches(self):
        loaded_a = _loaded(
            "a",
            [
                {"id": "a1", "name": "a1", "label": "Common one"},
                {"id": "a2", "name": "a2", "label": "Only A"},
            ],
        )
        loaded_b = _loaded(
            "b",
            [
                {"id": "b1", "name": "b1", "label": "Common one"},
                {"id": "b2", "name": "b2", "label": "Only B"},
            ],
        )
        matches = find_exact_matches(loaded_a, loaded_b)
        assert [(m.vertex_a_id, m.vertex_b_id) for m in matches] == [("a1", "b1")]
        assert all(m.kind == "exact" and m.score == 1.0 for m in matches)


class IntersectionOperationTests(SimpleTestCase):
    def test_intersection_induced_and_common_edge_modes(self):
        loaded_a, loaded_b = _intersection_pair()
        induced = run_intersection(
            [loaded_a, loaded_b],
            _settings(),
            intersection_edge_mode="induced",
            min_score=0.95,
        )
        common = run_intersection(
            [loaded_a, loaded_b],
            _settings(),
            intersection_edge_mode="common",
            min_score=0.95,
        )
        assert induced.operation == "intersection"
        assert induced.mode == "flat"
        assert induced.tree is None
        assert len(induced.vertices) == 2
        assert len(common.vertices) == 2
        assert {v.name for v in induced.vertices} == {"a1", "a2"}
        assert len(induced.edges) == 2
        assert len(common.edges) == 1
        common_edge = common.edges[0]
        assert {
            (source.ontology_id, source.entity_id) for source in common_edge.sources
        } == {("ontology-a", "ae1"), ("ontology-b", "be1")}
        induced_source_ids = {
            source.entity_id for edge in induced.edges for source in edge.sources
        }
        assert "ae2" in induced_source_ids
        assert "ae3" not in induced_source_ids
        assert "be2" not in induced_source_ids
        assert induced.stats["vertices"] == 2
        assert induced.stats["edges"] == 2
        assert set(induced.vertex_sources) == {v.id for v in induced.vertices}
        assert set(induced.edge_sources) == {e.id for e in induced.edges}

    def test_invalid_edge_mode_raises(self):
        loaded_a, loaded_b = _intersection_pair()
        with self.assertRaises(ValueError):
            run_intersection(
                [loaded_a, loaded_b],
                _settings(),
                intersection_edge_mode="unknown",
                min_score=0.95,
            )

    def test_intersection_three_ontologies_keeps_common_only(self):
        loaded_a, loaded_b = _intersection_pair()
        loaded_c = _loaded(
            "ontology-c",
            [
                {"id": "c1", "name": "c1", "label": "Common one"},
                {"id": "c2", "name": "c2", "label": "Other C"},
            ],
        )
        result = run_intersection(
            [loaded_a, loaded_b, loaded_c], _settings(), min_score=0.95
        )
        assert len(result.vertices) == 1
        assert result.vertices[0].name == "a1"
        assert result.vertices[0].sources[-1].ontology_id == "ontology-c"

    def test_intersection_default_min_score_and_empty_result(self):
        loaded_a = _loaded(
            "a", [{"id": "a1", "name": "a1", "label": "Neural network"}]
        )
        loaded_b = _loaded("b", [{"id": "b1", "name": "b1", "label": "Neural nets"}])
        result = run_intersection([loaded_a, loaded_b], _settings())
        assert len(result.vertices) == 1
        empty = run_intersection(
            [
                _loaded("a", [{"id": "a1", "name": "a1", "label": "Only A"}]),
                _loaded("b", [{"id": "b1", "name": "b1", "label": "Only B"}]),
            ],
            _settings(),
            min_score=0.95,
        )
        assert empty.vertices == []
        assert empty.edges == []
        assert empty.tree is None

    def test_exact_vertices_removed_before_sf_and_profile_text(self):
        loaded_a = _loaded(
            "a",
            [
                {"id": "a1", "name": "a1", "label": "Neural network", "profile_text": "alpha"}
            ],
        )
        loaded_b = _loaded(
            "b",
            [
                {"id": "b1", "name": "b1", "label": "Neural nets", "profile_text": "omega"}
            ],
        )
        result = run_intersection(
            [loaded_a, loaded_b], _settings(), min_score=0.8
        )
        assert len(result.vertices) == 0
        loaded_c = _loaded(
            "c",
            [
                {"id": "c1", "name": "c1", "label": "Neural nets", "profile_text": "alpha"}
            ],
        )
        result_match = run_intersection(
            [loaded_a, loaded_c], _settings(), min_score=0.8
        )
        assert len(result_match.vertices) == 1

    def test_hierarchy_intersection_builds_tree(self):
        loaded_a = _loaded(
            "a",
            [
                {"id": "root", "name": "root", "label": "Root"},
                {"id": "child", "name": "child", "label": "Child"},
            ],
            [
                {"id": "e1", "source": "root", "target": "child", "type_id": "H"},
            ],
            hierarchy_type_id="H",
        )
        loaded_b = _loaded(
            "b",
            [
                {"id": "root_b", "name": "root_b", "label": "Root"},
                {"id": "child_b", "name": "child_b", "label": "Child"},
            ],
            [
                {"id": "e2", "source": "root_b", "target": "child_b", "type_id": "H"},
            ],
            hierarchy_type_id="H",
        )
        result = run_intersection(
            [loaded_a, loaded_b], _settings("H", "Hierarchy"), min_score=0.95
        )
        assert result.mode == "hierarchy"
        assert result.tree is not None
        assert len(result.tree) == 1
        assert [child["label"] for child in result.tree[0]["children"]] == ["Child"]
        tree, warnings = build_tree(result)
        assert warnings == []
        assert tree is not None
