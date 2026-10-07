from src.sandy.cognition.interaction import (
    RecipientResolutionService,
    RecipientResolutionStatus,
)


class GraphResult:
    def __init__(self, status, entity=None, candidates=()):
        self.status = status
        self.entity = entity
        self.candidates = candidates


class Graph:
    def __init__(self, result):
        self.result = result
        self.queries = []

    def resolve_entity(self, query, *, entity_type):
        self.queries.append((query, entity_type))
        return self.result


def test_resolves_known_recipient_from_phase3_graph() -> None:
    person = type("Person", (), {"name": "Deepak Chauhan"})()
    graph = Graph(GraphResult("resolved", person, (person,)))
    result = RecipientResolutionService(graph).resolve("Deepak")
    assert result.status is RecipientResolutionStatus.RESOLVED
    assert result.can_handoff is True
    assert graph.queries == [("Deepak", "person")]


def test_preserves_multiple_candidates_without_guessing() -> None:
    candidates = (object(), object())
    result = RecipientResolutionService(Graph(GraphResult("ambiguous", candidates=candidates))).resolve("John")
    assert result.status is RecipientResolutionStatus.AMBIGUOUS
    assert result.can_handoff is False
    assert len(result.candidates) == 2


def test_distinguishes_unresolved_and_not_found() -> None:
    empty = RecipientResolutionService(Graph(GraphResult("missing"))).resolve("")
    absent = RecipientResolutionService(Graph(GraphResult("missing"))).resolve("Nobody")
    assert empty.status is RecipientResolutionStatus.UNRESOLVED
    assert absent.status is RecipientResolutionStatus.NOT_FOUND
