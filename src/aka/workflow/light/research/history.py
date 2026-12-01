"""Export and load immutable research packages, separate from current evidence."""
from __future__ import annotations
import argparse
from contextlib import nullcontext
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile

FORMAT = 'aka.research-history.v1'


def _files(root):
    for p in sorted(root.rglob('*')):
        if p.is_symlink() or not (p.is_file() or p.is_dir()):
            raise ValueError(f'Research package requires regular files: {p}')
        if p.is_file():
            yield p.relative_to(root).as_posix(), p


def _digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_package(root):
    root = Path(root)
    if root.is_symlink():
        raise ValueError('Research package root cannot be a symlink')
    files = dict(_files(root))
    manifest = json.loads(files['manifest.json'].read_text())
    if manifest.get('format') != FORMAT or not isinstance(manifest.get('files'), dict):
        raise ValueError('Unsupported research history package')
    expected = manifest['files']
    if set(files) != set(expected) | {'manifest.json'}:
        raise ValueError('Research history file inventory changed')
    for name, digest in expected.items():
        if PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts or _digest(files[name]) != digest:
            raise ValueError(f'Research history integrity failure: {name}')
    if 'research-library/index.md' not in expected:
        raise ValueError('Research history has no index')
    return manifest


def export_package(campaign, destination):
    from aka.workflow.light.host.journal import _catalog_version_entries, _publish_research_library_tree
    campaign, destination = Path(campaign).resolve(), Path(destination).resolve()
    if destination.exists():
        raise ValueError(f'Destination already exists: {destination}')
    catalog = campaign / 'research-catalog'
    events = []
    lock = catalog / 'events/lock'
    # Match the Catalog writer's lock, without rebuilding snapshots or writing source files.
    with (lock.open('rb') if lock.exists() else nullcontext()) as descriptor:
        if descriptor is not None:
            fcntl.flock(descriptor, fcntl.LOCK_SH)
        for p in sorted((catalog / 'events').glob('events-*.jsonl')) + [catalog / 'events/events.jsonl']:
            if p.exists():
                events.extend(json.loads(line) for line in p.read_text().splitlines() if line.strip())
    if not events:
        raise ValueError('Campaign has no Research Catalog events')
    if any(e.get('type') == 'direction.observed' for e in events):
        raise ValueError('Legacy Direction records must be migrated to Idea documents before export')
    versions = _catalog_version_entries(catalog_root=catalog, catalog_events=events, events=events, trajectory=None)
    if not versions:
        raise ValueError('Campaign has no Idea or Experiment records')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix='.research-export-') as tmp:
        stage = Path(tmp) / 'package'
        stage.mkdir()
        _publish_research_library_tree(stage, versions, canonical=False)
        ids = {rid for _, public, _, _ in versions.values() for rid in public.get('gateway_record_ids', [])}
        missing = []
        for rid in sorted(ids):
            if not isinstance(rid, str) or Path(rid).name != rid or not rid.startswith('gateway-'):
                raise ValueError(f'Invalid Gateway Record identity: {rid!r}')
            source = campaign / 'measurements/records' / rid / 'record.json'
            if source.is_file() and not source.is_symlink():
                target = stage / 'records' / (rid + '.json')
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(source, target)
            else:
                missing.append(rid)
        identities = {(kind, identity) for kind, identity, _ in versions}
        manifest = dict(format=FORMAT, source_campaign=str(campaign),
                        source_sequence=max(e.get('sequence', 0) for e in events),
                        counts={k: sum(kind == k for kind, _ in identities) for k in ('ideas', 'experiments')},
                        missing_gateway_record_ids=missing,
                        files={name: _digest(p) for name, p in _files(stage)})
        (stage / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        validate_package(stage)
        os.rename(stage, destination)
    return manifest


def prepare_history(campaign_root, sources):
    root = Path(campaign_root).resolve() / 'research-history'
    sources = [str(Path(p).expanduser().absolute()) for p in sources]
    if not sources:
        if root.exists():
            raise ValueError('Research history configuration removed on resume')
        return
    if root.exists():
        if json.loads((root / 'imports.json').read_text()) != sources:
            raise ValueError('Research history configuration changed on resume')
        for p in sorted(root.glob('package-*')):
            validate_package(p)
        return
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent, prefix='.research-import-') as tmp:
        stage = Path(tmp) / 'history'
        stage.mkdir()
        lines = ['# Imported research history', '',
                 'Historical observations, not current Campaign measurements or accepted submissions.',
                 'Read the documents and evidence before reuse; remeasure on the current task and hardware.',
                 'Historical IDs belong to their source package. Create local records and cite these paths; do not revise imported IDs.', '',
                 '| Package | Ideas | Experiments | Research | Evidence |',
                 '| --- | ---: | ---: | --- | --- |']
        for n, source in enumerate(sources, 1):
            validate_package(Path(source))
            name = f'package-{n:04d}'
            shutil.copytree(source, stage / name, symlinks=True)
            manifest = validate_package(stage / name)
            counts = manifest['counts']
            lines.append(f'| {name} | {counts["ideas"]} | {counts["experiments"]} | [Index]({name}/research-library/index.md) | [Manifest]({name}/manifest.json) |')
        (stage / 'index.md').write_text('\n'.join(lines) + '\n')
        (stage / 'imports.json').write_text(json.dumps(sources))
        os.rename(stage, root)


def install_history(campaign_root, workspace):
    root = Path(campaign_root).resolve() / 'research-history'
    if not root.exists():
        return
    target = Path(workspace) / 'research-history'
    if target.is_symlink():
        raise ValueError('Research history projection cannot be a symlink')
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(root, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campaign', type=Path)
    parser.add_argument('destination', type=Path, help='new portable package directory')
    args = parser.parse_args()
    manifest = export_package(args.campaign, args.destination)
    print(json.dumps({k: v for k, v in manifest.items() if k != 'files'}, indent=2))


if __name__ == '__main__':
    main()
