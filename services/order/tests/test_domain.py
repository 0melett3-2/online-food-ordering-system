import itertools

from app.domain import ALLOWED_TRANSITIONS, OrderStatus, can_transition

S = OrderStatus


def test_allowed_transitions_match_design():
    allowed = {(a, b) for a, targets in ALLOWED_TRANSITIONS.items() for b in targets}
    assert allowed == {
        (S.PENDING, S.PAID), (S.PENDING, S.PAYMENT_FAILED), (S.PENDING, S.CANCELLED),
        (S.PAYMENT_FAILED, S.PENDING),
        (S.PAID, S.DELIVERING), (S.DELIVERING, S.COMPLETED),
    }


def test_every_other_transition_is_rejected():
    for a, b in itertools.product(S, S):
        expected = b in ALLOWED_TRANSITIONS[a]
        assert can_transition(a, b) is expected


def test_terminal_states_and_no_self_transition():
    assert not ALLOWED_TRANSITIONS[S.COMPLETED] and not ALLOWED_TRANSITIONS[S.CANCELLED]
    assert all(not can_transition(s, s) for s in S)
    assert not can_transition(S.PAID, S.CANCELLED)  # đã thanh toán thì không hủy được (không hoàn tiền)
