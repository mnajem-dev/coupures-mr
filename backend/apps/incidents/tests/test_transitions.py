"""Exemple de test à suivre : il vérifie les transitions du cycle de vie sans base de données."""

from apps.incidents.models import Incident

S = Incident.Status


def make(status):
    return Incident(status=status)


def test_reported_can_be_confirmed():
    assert make(S.REPORTED).can_transition_to(S.CONFIRMED)


def test_resolved_is_final():
    for target in S:
        assert not make(S.RESOLVED).can_transition_to(target)


def test_cannot_skip_back_to_reported():
    assert not make(S.IN_PROGRESS).can_transition_to(S.REPORTED)
