from copy import deepcopy

import pytest

from aka.workflow.light.host.journal import _progress_markdown


@pytest.mark.parametrize('modules', [(), ('ideas',), ('experiments',), ('ideas', 'experiments')])
def test_research_state_cannot_change_progress_or_choose_next_work(modules):
    winner = dict(kernel_commit_id='accepted', gateway_record_id='gateway-result',
                  latency_us_geomean=4.25, lineage='T1')
    board = dict(current_lineage='T1', lineages={'T1': {'working_kernel_commit_id': 'measured'}, 'T2': {}},
                 submitted_winners={'lineages': {'T1': winner}, 'global_best': winner},
                 latest_result=dict(operation='evaluate', status='completed', correctness_status='PASS',
                                    kernel_commit_id='measured', gateway_record_id='gateway-latest'),
                 pareto_frontier=dict(evaluation_count=1, shape_count=1, best_by_shape={
                     '0': dict(latency_us=3.5, kernel_commit_id='accepted', gateway_record_id='gateway-result')}))
    original = _progress_markdown(board, modules=frozenset(modules)).decode()
    changed = deepcopy(board)
    idea = dict(idea_id='idea-private-scope', name='Do this next', status='open',
                access='peer_read_only', local_rank=1, shared_rank=1, content='Research interpretation')
    changed.update(open_queue=[idea], shared_idea_pool=[idea],
                   paused_ideas=[dict(idea, status='blocked', analysis='Historical blocker')])
    changed['lineages']['T1'].update(active_idea_ids=[idea['idea_id']], focus_idea_id=idea['idea_id'])
    assert _progress_markdown(changed, modules=frozenset(modules)).decode() == original
    assert original.count('research-library/index.md') == int(bool(modules))
    assert '| `T1` | `measured` | `accepted` |' in original
    assert '| `0` | 3.5 | `accepted` | `gateway-result` |' in original
    assert 'gateway-latest' in original
    assert 'Global best accepted submission' in original
    assert 'Suggested next' not in original
    assert 'Focus Idea' not in original
    assert 'attempts.md' not in original


def test_progress_preserves_latest_infrastructure_evidence_without_inventing_blocker():
    board = {'latest_result': dict(operation='command', status='failed', gateway_record_id='gateway-failed',
                                   error=dict(error_class='infra', message='connection reset'))}
    failed = _progress_markdown(board).decode()
    assert 'infra: connection reset; evidence `gateway-failed`' in failed
    board['latest_result'] = dict(operation='evaluate', status='completed')
    recovered = _progress_markdown(board).decode()
    assert 'connection reset' not in recovered
    assert 'none in the latest visible result' in recovered
    assert 'Global best accepted submission' not in recovered
