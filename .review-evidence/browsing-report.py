from pathlib import Path
import json
import os

output = Path(__file__).resolve().parent / 'pr-12892'
spec = json.loads((output / 'spec.json').read_text())
coverage = json.loads((output / 'summary.json').read_text())
faults = json.loads((output / 'faults.json').read_text())
parent, head = coverage['refs']
rows = [
    '# Browsing tests in PR #12892',
    '',
    f'The comparison runs every added, modified and deleted app test file on the side where it exists. Git verified the same lockfile on parent `{parent}` and head `{head}`. All tests used shuffled seed `54421`.',
    '',
    '| Revision | jsdom | Chromium |',
    '| --- | ---: | ---: |',
]
for side, result in zip(['Parent', 'Head'], coverage['cases']):
    rows.append(f"| {side} | {result['jsdom']} | {result['chromium']} |")
rows += [
    '',
    '## Covered source positions',
    '',
    f'The product scope includes {len(spec["product"])} modules beside changed tests with a matching base filename. Git verified the source of every selected module. Lines use the start of each statement, statements and functions use spans, and branches use span, type and arm. A position counts as covered when jsdom or Chromium hit it. The artifact includes the selected paths and lists every position gained and lost.',
    '',
    '| Metric | Parent | Head | Gained | Lost |',
    '| --- | ---: | ---: | ---: | ---: |',
]
for metric, result in coverage['total'].items():
    assert result['unmatched'] == 0
    rows.append(f"| {metric} | {result['before']} / {result['total']} | {result['after']} / {result['total']} | {len(result['gained'])} | {len(result['lost'])} |")
rows += [
    '',
    '## Behavior checks',
    '',
    'I made each temporary edit separately on both revisions and reran the corresponding test file. The head uses a Chromium case for the filter controls. The counts show failing cases in the selected tests. The artifact includes the exact edits, selection criteria and failing assertions.',
    '',
    '| Fault | Parent | Head |',
    '| --- | ---: | ---: |',
]
left = [row for row in faults if row['side'] == 'parent']
right = [row for row in faults if row['side'] == 'head']
assert len(left) == len(right) == 4
for a, b in zip(left, right):
    assert a['spec'] == b['spec'] and b['failed']
    rows.append(f"| {a['spec']['name']} | {len(a['failed'])} | {len(b['failed'])} |")
report = '\n'.join(rows) + '\n'
(output/'summary.md').write_text(report)
if os.environ.get('GITHUB_STEP_SUMMARY'):
    Path(os.environ['GITHUB_STEP_SUMMARY']).write_text(report)
print(report)
