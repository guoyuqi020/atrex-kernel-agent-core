from aka.workflow.light.host.journal import _publish_research_library_tree


def entry(kind, identity, version, **fields):
    singular = 'idea' if kind == 'ideas' else 'experiment'
    prefix = f"ideas/{fields['idea_id']}/" if kind == 'experiments' and fields.get('idea_id') else ''
    return (f'research-library/{prefix}{kind}/{identity}/v{version}/{singular}.json',
            {f'{singular}_id': identity, **fields}, {}, set())


def test_attempt_projection_latest_visible_complete_and_refresh(tmp_path):
    versions = {('ideas', 'd1', 1): entry('ideas', 'd1', 1, name='Stores', supporting_experiment_ids=[])}
    # More than a recent-history shortlist; include unsupported and failed attempts.
    for n in range(80):
        eid = f'e{n:03d}'
        versions[('experiments', eid, 1)] = entry(
            'experiments', eid, 1, idea_id='d1', name='Failed | trial <probe>',
            claim_review_quality='unsupported', implementation='A | B\n<probe>',
            interpretation='Regression; cause not established', expectations=[
                dict(scope='long', prediction='faster', observation='slower', assessment='missed'),
                dict(scope='short', prediction='no regression', observation='not measured', assessment='unresolved')])
    versions[('experiments', 'unlinked', 1)] = entry('experiments', 'unlinked', 1, name='unlinked')
    _publish_research_library_tree(tmp_path, versions, canonical=False)
    path = tmp_path / 'research-library/ideas/d1/attempts.md'
    first = path.read_text()
    assert 'e079' in first and 'e000' in first and 'unlinked' not in first
    assert '| Experiment ID | Title | Latest version | Document |' in first
    assert 'Failed &#124; trial &lt;probe&gt;' in first
    assert first.count('| `e000` |') == 1
    assert 'Method / difference' not in first and 'Not recorded' not in first
    assert 'Regression; cause not established' not in first
    index = tmp_path / 'research-library/index.md'
    assert 'unlinked' in index.read_text() and '`d1`' in index.read_text()
    # A later visible revision updates only the derived view, not old JSON.
    old = (tmp_path / 'research-library/ideas/d1/experiments/e000/v1/experiment.json').read_bytes()
    versions[('experiments', 'e000', 2)] = entry('experiments', 'e000', 2, idea_id='d1', name='New result', implementation='reuse', expectations=[])
    _publish_research_library_tree(tmp_path, versions, canonical=False)
    assert 'e000/v2/experiment.md' in path.read_text() and 'e000/v1/experiment.md' not in path.read_text()
    assert old == (tmp_path / 'research-library/ideas/d1/experiments/e000/v1/experiment.json').read_bytes()
    # A frozen visibility snapshot cannot leak the newer revision from disk.
    del versions[('experiments', 'e000', 2)]
    _publish_research_library_tree(tmp_path, versions, canonical=False)
    assert path.read_text() == first
    # Removed links and absent fields remain honest; empty Idea still has a view.
    versions = {('ideas', 'd1', 1): versions[('ideas', 'd1', 1)]}
    _publish_research_library_tree(tmp_path, versions, canonical=False)
    assert 'No linked Experiments are visible yet.' in path.read_text()

"""Research documents retain audit/evidence without imposing a thought protocol."""
import importlib.util
import json
from pathlib import Path

import jsonschema
import pytest

from aka.workflow.light.host.errors import AgentRequestError
from aka.workflow.light.host.journal import (
    SupervisorJournalService, project_campaign_research_library,
    publish_catalog_shared_research,
)
from aka.workflow.light.host.request_feedback import journal_schema
from test_research_decision_feedback import service_at, measured_trial, review


def save(service, kind, **body):
    result = service.execute({"operation": "idea_update" if kind == "idea" else "experiment_record",
                              "request": body})
    assert result.get("workspace_projection", {}).get("status") != "stale", result
    assert (service.workspace / result["document_path"]).is_file()
    return result


def metadata(service, result):
    return json.loads((service.workspace / result["archive_path"]).read_text())


@pytest.mark.parametrize('kind', ['idea', 'experiment'])
def test_markdown_versions_links_and_frozen_attachments(tmp_path, kind):
    service = service_at(tmp_path / 'campaign', ('ideas', 'experiments'), None, claim_review_enabled=False)
    gateway = measured_trial(service, 1)
    raw = service.measurement_root / 'records' / gateway / 'record.json'
    original_evidence = raw.read_bytes()
    extra = {}
    attachment = service.workspace / 'scratch/probe.txt'
    attachment.parent.mkdir(parents=True)
    attachment.write_text('original probe')
    if kind == 'experiment':
        extra['references'] = ['scratch/probe.txt']
    content = '# Trial\n\n    indented code\n\nTentative: reuse remains untested.\n'
    first = save(service, kind, name='Trial', content=content, gateway_record_ids=[gateway], **extra)
    identity = first[f'{kind}_id']
    before = (service.workspace / first['document_path']).read_bytes()
    assert 'content' not in metadata(service, first)
    canonical_json = service.research_library_root / Path(first['archive_path']).relative_to('research-library')
    assert 'content' not in json.loads(canonical_json.read_text())
    assert canonical_json.with_suffix('.md').read_text() == content
    assert before.decode() == content
    assert metadata(service, first)["gateway_record_ids"] == [gateway]
    assert first['review']['review_skipped'] is True
    attachment.write_text('changed probe')
    second = save(service, kind, **{f'{kind}_id': identity}, content='Correction: attribution is uncertain.')
    assert second['revision'] == first['revision'] + 1
    assert metadata(service, second)['gateway_record_ids'] == [gateway]
    assert (service.workspace / first['document_path']).read_bytes() == before
    assert raw.read_bytes() == original_evidence
    if kind == 'experiment':
        for result in (first, second):
            archived = metadata(service, result)['references'][0]
            assert (service.workspace / archived).read_text() == 'original probe'


def test_relink_and_detach_updates_attempt_views_without_rewriting_history(tmp_path):
    service = service_at(tmp_path / 'campaign', ('ideas', 'experiments'), None, claim_review_enabled=False)
    a = save(service, 'idea', name='A', content='Memory reuse', status='closed')
    b = save(service, 'idea', name='B', content='Scheduling')
    experiment = save(service, 'experiment', name='Probe', content='Failed; cause unknown.', idea_id=a['idea_id'])
    path_a = service.workspace / f"research-library/ideas/{a['idea_id']}/attempts.md"
    path_b = service.workspace / f"research-library/ideas/{b['idea_id']}/attempts.md"
    identity = experiment['experiment_id']
    assert identity in path_a.read_text()
    moved = save(service, 'experiment', experiment_id=identity, idea_id=b['idea_id'])
    assert identity not in path_a.read_text()
    assert identity in path_b.read_text()
    assert metadata(service, experiment)['idea_id'] == a['idea_id']
    detached = save(service, 'experiment', experiment_id=identity, idea_id=None)
    assert 'idea_id' not in metadata(service, detached)
    assert identity not in path_b.read_text()
    assert metadata(service, moved)['idea_id'] == b['idea_id']


@pytest.mark.parametrize('synchronization', ['synchronous', 'asynchronous'])
def test_peer_versions_watermark_and_owner_protection(tmp_path, synchronization):
    root = tmp_path / 'campaign'
    owner = service_at(root, ('ideas', 'experiments'), None, claim_review_enabled=False)
    owner.research_synchronization = synchronization
    lineage = root / 'lineages/t0002'
    workspace = lineage / 'agent-workspace'
    workspace.mkdir(parents=True)
    peer = SupervisorJournalService(workspace=workspace, campaign_root=lineage,
        evidence_root=lineage / 'runtime-audit', research_root=lineage / 'research',
        measurement_root=root / 'measurements', tool_modules=('ideas', 'experiments'),
        research_synchronization=synchronization, origin={'trajectory': 2})
    from aka.experiment.measurement_store import MeasurementStore
    store = MeasurementStore(owner.measurement_root)
    with store.reserve({"operation": "env", "options": {}, "inputs": {}}, {}, reusable=False) as task:
        record = task.finish({"exit_code": 0, "stdout": "device facts", "stderr": "",
            "agent_result": {"operation": "env", "status": "completed", "result": {"stdout": "device facts"}}}, cacheable=False)
    gateway = record["gateway_record_id"]
    owner.observe_measurement({"operation": "env", "status": "completed", "result": {}, "gateway_record_id": gateway})
    first = save(owner, 'idea', name='Parallelism', content='Uncertain idea', gateway_record_ids=[gateway])
    watermark = owner.research_catalog.read()['sequence']
    common = dict(catalog_root=owner.research_catalog_root, trajectory=2,
                  synchronization=synchronization, peer_through_sequence=watermark)
    project_campaign_research_library(workspace=workspace, **common)
    old = workspace / first['document_path']
    assert old.exists()
    revised = save(owner, 'idea', idea_id=first['idea_id'], content='Updated understanding', status='paused')
    if synchronization == 'asynchronous':
        # Save itself fans out to the registered peer, without restarting it.
        assert (workspace / revised['document_path']).exists()
    project_campaign_research_library(workspace=workspace, **common)
    assert (workspace / revised['document_path']).exists() is (synchronization == 'asynchronous')
    assert 'Uncertain idea' in old.read_text()
    assert 'content' not in json.loads(old.with_suffix('.json').read_text())
    publish_catalog_shared_research(research_root=lineage, **common)
    with pytest.raises(AgentRequestError, match='read-only'):
        save(peer, 'idea', idea_id=first['idea_id'], content='Cannot overwrite owner')
    linked = save(peer, 'experiment', name='Independent probe', content='No result yet', idea_id=first['idea_id'])
    assert metadata(peer, linked)['owner_lineage'] == 'T2'
    assert metadata(peer, linked)['idea_id'] == first['idea_id']
    assert (workspace / 'records' / f'{gateway}.json').exists()
    assert store.read(gateway) == record
    if synchronization == 'synchronous':
        common['peer_through_sequence'] = owner.research_catalog.read()['sequence']
        project_campaign_research_library(workspace=workspace, **common)
        assert (workspace / revised['document_path']).exists()


@pytest.mark.parametrize('kind', ['idea', 'experiment'])
def test_client_document_and_help_match_runtime_schema(tmp_path, kind):
    path = Path(__file__).parents[1] / 'src/aka/resources/tools/sandbox.py'
    spec = importlib.util.spec_from_file_location('research_client', path)
    client = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(client)
    draft = tmp_path / 'draft.md'
    draft.write_text('# A useful question\n\nNo fixed sections required.\n')
    command = f'record-{kind}'
    payload = client.journal_request(command, ['--kind', command, '--document', str(draft)])
    schema = journal_schema(payload['operation'], payload['request'], ideas_enabled=True, experiments_enabled=True)
    jsonschema.validate(payload['request'], schema)
    assert payload['request']['content'] == draft.read_text()
    assert payload['request']['name'] == 'A useful question'
    result = save(service_at(tmp_path / 'campaign', ('ideas', 'experiments'), None,
                             claim_review_enabled=False), kind, **payload['request'])
    assert result['revision'] == 1


def test_unsupported_experiment_still_preserves_observation(tmp_path):
    service = service_at(tmp_path / 'campaign', ('experiments',), lambda *a, **k: review('unsupported'))
    result = save(service, 'experiment', name='Uncertain attribution', content='Observed slower; cause uncertain.')
    assert result['review']['archive_status'] == 'archived'
    assert result['review']['claim_review_quality'] == 'unsupported'
    assert 'will not be archived' not in result['review']['runtime_action']
    assert 'content' not in metadata(service, result)
    assert (service.workspace / result['document_path']).read_text().startswith('Observed slower')


@pytest.mark.parametrize("kind", ["idea", "experiment"])
def test_reload_latest_document_and_revise_without_footer_or_title_drift(tmp_path, kind):
    service = service_at(tmp_path / 'campaign', ('ideas', 'experiments'), None, claim_review_enabled=False)
    source = Path(__file__).parents[1] / 'src/aka/resources/tools/sandbox.py'
    spec = importlib.util.spec_from_file_location('reload_client', source)
    client = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(client)
    gateway = measured_trial(service, 1)
    # Authored Evidence sections are legitimate prose, not generated metadata to strip.
    content = "Plain body without a heading.\n\n## Evidence\nMy own observations.\n"
    first = save(service, kind, name='Stable title', content=content, gateway_record_ids=[gateway])
    identity = first[f'{kind}_id']
    history = service.workspace / 'research-library' / f'{kind}s' / identity
    originals = {}
    # Cross the v9/v10 boundary and reload each version rather than reuse a draft.
    for number in range(2, 12):
        latest = max(history.glob('v[0-9]*'), key=lambda p: int(p.name[1:]))
        assert latest.name == f'v{number - 1}'
        archived = latest / f'{kind}.md'
        originals[archived] = archived.read_bytes()
        draft = tmp_path / f'different-scratch-name-{number}.md'
        content = archived.read_text() + f"\nCorrection {number}.\n"
        draft.write_text(content)
        payload = client.journal_request(f'record-{kind}', [
            '--kind', f'record-{kind}', '--document', str(draft), '--id', identity])
        assert 'name' not in payload['request']
        result = save(service, kind, **payload['request'])
        data = metadata(service, result)
        assert data['name'] == 'Stable title'
        assert data['gateway_record_ids'] == [gateway]
        assert 'content' not in data
        assert (service.workspace / result['document_path']).read_text() == content
        assert content.count('## Evidence') == 1
        assert all(path.read_bytes() == raw for path, raw in originals.items())
    renamed = client.journal_request(f'record-{kind}', [
        '--kind', f'record-{kind}', '--document', str(draft), '--id', identity, '--name', 'New title'])
    assert metadata(service, save(service, kind, **renamed['request']))['name'] == 'New title'


def test_research_index_numeric_latest_visibility_links_and_empty(tmp_path):
    import re
    versions = {('ideas', 'i', 1): entry('ideas', 'i', 1, name='Shared idea')}
    for v in (1, 9, 10):
        versions[('experiments', 'e', v)] = entry('experiments', 'e', v, name=f'Trial {v}', content=f'body {v}')
    _publish_research_library_tree(tmp_path, versions, canonical=False)
    index = tmp_path / 'research-library/index.md'
    assert index.read_text().count('| `e` |') == 1
    assert 'experiments/e/v10/experiment.md' in index.read_text()
    for link in re.findall(r'\[Open\]\(([^)]+)\)', index.read_text()):
        assert (index.parent / link).is_file()
    del versions[('experiments', 'e', 10)]
    _publish_research_library_tree(tmp_path, versions, canonical=False)
    assert 'Trial 10' not in index.read_text()
    assert 'experiments/e/v9/experiment.md' in index.read_text()
    _publish_research_library_tree(tmp_path, {}, canonical=False)
    assert 'No research documents are visible yet.' in index.read_text()
    assert 'Trial' not in index.read_text() and not (index.parent / 'ideas/i/attempts.md').exists()


@pytest.mark.parametrize('kind', ['idea', 'experiment'])
def test_metadata_only_archive_preserves_body_on_sparse_revision_and_review(tmp_path, kind):
    targets = []
    def reviewer(root, **kwargs):
        targets.append(json.loads((root / 'submissions/target.json').read_text()))
        return review()
    service = service_at(tmp_path / 'campaign', ('ideas', 'experiments'), reviewer)
    body = '# Notes\n\nUnicode 正文, exact trailing newline.\n'
    first = save(service, kind, name='Notes', content=body)
    identity = first[f'{kind}_id']
    # A fresh Runtime instance reconstructs history from the central store.
    resumed = SupervisorJournalService(workspace=service.workspace, campaign_root=service.campaign_root,
        evidence_root=service.evidence_root, research_root=service.research.root,
        measurement_root=service.measurement_root, tool_modules=('ideas', 'experiments'),
        claim_reviewer=reviewer, claim_review_enabled=True)
    revised = save(resumed, kind, **{f'{kind}_id': identity}, name='Renamed')
    assert targets[-1]['content'] == body
    assert metadata(resumed, revised)['name'] == 'Renamed'
    assert 'content' not in metadata(resumed, revised)
    assert (resumed.workspace / revised['document_path']).read_text() == body
    assert (resumed.workspace / first['document_path']).read_text() == body


def test_idea_directory_snapshot_and_attempt_reassociation(tmp_path):
    service = service_at(tmp_path / 'campaign', ('ideas', 'experiments'), None, claim_review_enabled=False)
    docs = {'proposal.md': '# Parallelism\n', 'design.md': 'Reuse first\n', 'tasks.md': '- [ ] Trial\n'}
    first = save(service, 'idea', name='Parallelism', documents=docs)
    root = service.workspace / first['document_directory']
    assert first['document_path'].endswith('/proposal.md')
    assert {p.name for p in root.iterdir() if p.suffix == '.md'} == set(docs)
    assert all((root / name).read_text() == text for name, text in docs.items())
    assert 'documents' not in metadata(service, first)
    revised = save(service, 'idea', idea_id=first['idea_id'], base_revision=1,
                   documents={'proposal.md': '# Parallelism\n', 'tasks.md': '- [x] Trial\n'})
    assert not (service.workspace / revised['document_directory'] / 'design.md').exists()
    assert (root / 'design.md').read_text() == docs['design.md']
    with pytest.raises(AgentRequestError, match='changed'):
        save(service, 'idea', idea_id=first['idea_id'], base_revision=1, content='stale')
    draft = save(service, 'experiment', name='Trial', content='Compiler failed; hypothesis untested')
    old_path = service.workspace / draft['document_path']
    linked = save(service, 'experiment', experiment_id=draft['experiment_id'], idea_id=first['idea_id'])
    assert f"ideas/{first['idea_id']}/experiments/" in linked['document_path']
    assert old_path.is_file()
    attempts = service.workspace / 'research-library/ideas' / first['idea_id'] / 'attempts.md'
    import re
    for link in re.findall(r'\[Open\]\(([^)]+)\)', attempts.read_text()):
        assert (attempts.parent / link).is_file()
    assert draft['experiment_id'] not in (service.workspace / 'research-library/index.md').read_text()
    detached = save(service, 'experiment', experiment_id=draft['experiment_id'], idea_id=None)
    assert detached['document_path'].startswith('research-library/experiments/')
    assert draft['experiment_id'] not in attempts.read_text()
    assert (service.workspace / linked['document_path']).is_file()


def test_idea_directory_client_schema_and_peer_watermark(tmp_path):
    source = Path(__file__).parents[1] / 'src/aka/resources/tools/sandbox.py'
    spec = importlib.util.spec_from_file_location('directory_client', source)
    client = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(client)
    draft = tmp_path / 'draft'
    draft.mkdir()
    (draft / 'proposal.md').write_text('# Reuse\n')
    (draft / 'spec.md').write_text('Keep the task contract\n')
    payload = client.journal_request('record-idea', ['--kind', 'record-idea', '--directory', str(draft)])
    jsonschema.validate(payload['request'], journal_schema('idea_update', payload['request'], ideas_enabled=True))
    owner = service_at(tmp_path / 'campaign', ('ideas', 'experiments'), None, claim_review_enabled=False)
    result = save(owner, 'idea', **payload['request'])
    peer = tmp_path / 'peer'
    common = dict(catalog_root=owner.research_catalog_root, workspace=peer, trajectory=2,
                  synchronization='synchronous', peer_through_sequence=owner.research_catalog.read()['sequence'])
    project_campaign_research_library(**common)
    assert (peer / result['document_directory'] / 'spec.md').read_text() == 'Keep the task contract\n'
    newer = save(owner, 'idea', idea_id=result['idea_id'], documents={'proposal.md':'# New\n','design.md':'Different\n'})
    project_campaign_research_library(**common)
    assert not (peer / newer['document_path']).exists()
    common['peer_through_sequence'] = owner.research_catalog.read()['sequence']
    project_campaign_research_library(**common)
    assert (peer / newer['document_path']).read_text() == '# New\n'
    (draft / 'proposal.md').unlink()
    (draft / 'proposal.md').symlink_to(source)
    with pytest.raises(SystemExit):
        client.journal_request('record-idea', ['--kind','record-idea','--directory',str(draft)])


def test_nested_attempt_attachments_and_review_keep_evidence(tmp_path):
    targets = []
    def reviewer(root, **kwargs):
        targets.append(json.loads((root / 'submissions/target.json').read_text()))
        return review()
    service = service_at(tmp_path / 'campaign', ('ideas', 'experiments'), reviewer)
    idea = save(service, 'idea', name='Program', documents={
        'proposal.md':'# Goal\n', 'design.md':'Try both branches\n'})
    assert targets[-1]['documents']['design.md'] == 'Try both branches\n'
    artifact = service.workspace / 'scratch/probe.txt'
    artifact.parent.mkdir(exist_ok=True)
    artifact.write_text('frozen output')
    trial = save(service, 'experiment', name='Probe', content='Observed failure',
                 idea_id=idea['idea_id'], references=['scratch/probe.txt'])
    data = metadata(service, trial)
    assert data['references']
    for path in data['references']:
        assert (service.workspace / path).read_text() == 'frozen output'
        assert f"ideas/{idea['idea_id']}/experiments/" in path
    artifact.write_text('new output')
    revised = save(service, 'experiment', experiment_id=trial['experiment_id'], content='Cause unknown')
    assert all((service.workspace / path).read_text() == 'frozen output'
               for path in metadata(service, revised)['references'])
