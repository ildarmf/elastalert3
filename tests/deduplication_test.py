import datetime as dt
import json
from pathlib import Path

import pytest

from elastalert.ruletypes import AnyRule
from elastalert.util import EAException, dt_to_ts

START = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
CONFIG = dict(enabled=True, threshold=100, timeframe={'minutes': 5},
              fields=['labels.component', '@l', '@m'], case_insensitive_fields=['@l'])


def engine(**changes):
    return AnyRule(dict(timestamp_field='time', include=['time'], deduplication={**CONFIG, **changes}))


def event(seconds=0, **changes):
    return {'time': START + dt.timedelta(seconds=seconds), 'labels': {'component': 'api'},
            '@l': 'ERROR', '@m': 'request failed', **changes}


@pytest.mark.parametrize('count', [1, 99, 100, 101, 10000])
def test_scroll_pages(count):
    rule = engine()
    assert 'labels.component' in rule.rules['include']
    data = [event(i % 299) for i in reversed(range(count))]
    rule.add_data(data[:50])
    rule.add_data(data[50:])
    assert not rule.matches
    rule.garbage_collect(START + dt.timedelta(minutes=5))
    rule.garbage_collect(START + dt.timedelta(minutes=5))
    assert len(rule.matches) == (count if count < 100 else 1)
    if count >= 100:
        assert rule.matches[0]['deduplication_summary'] == dict(
            count=count, first=dt_to_ts(START), last=dt_to_ts(event(min(298, count - 1))['time']))
    else:
        assert all('deduplication_summary' not in row for row in rule.matches)


def test_keys_and_boundaries():
    rule = engine(threshold=2)
    rule.add_data([event(), event(299, **{'@l': 'error'}), event(300), event(labels={}), event(labels={}),
                   event(**{'@m': []}), event(**{'@m': []}), event(**{'@m': 'REQUEST FAILED'}), event(labels={'component': 'API'})])
    rule.garbage_collect(START + dt.timedelta(minutes=6))
    assert len(rule.matches) == 8
    assert [m['deduplication_summary']['count'] for m in rule.matches if 'deduplication_summary' in m] == [2]
    rule.add_data([event(301)])
    rule.garbage_collect(START + dt.timedelta(minutes=7))
    assert len(rule.matches) == 9


@pytest.mark.parametrize('change', [dict(threshold=True), dict(threshold=1), dict(fields=[]), dict(fields='x'),
                                    dict(timeframe={'minutes': 0}), dict(timeframe={'bad': 3}),
                                    dict(case_insensitive_fields=['unknown']), dict(enabled='false')])
def test_bad_config(change):
    with pytest.raises(EAException):
        engine(**change)


def test_disabled():
    rule = engine(enabled=False)
    rule.add_data([event(), event()])
    assert len(rule.matches) == 2


@pytest.mark.parametrize('version', ['7', '8'])
def test_key_mapping(version):
    path = Path(__file__).resolve().parents[1] / 'elastalert' / 'es_mappings' / version / 'elastalert.json'
    assert json.loads(path.read_text())['properties']['aggregation_key_v2']['type'] == 'keyword'


@pytest.mark.parametrize('key', ['123456789', '143.244.55.77', 'server-01'])
def test_aggregate_write_and_recovery(ea, key):
    rule = ea.rules[0]
    rule.update(aggregation_key='key', aggregation=dt.timedelta(minutes=1), current_aggregate_id={}, aggregate_alert_time={})
    ea.writeback_es.search.return_value = {'hits': {'hits': []}}
    ea.add_aggregated_alert({'@timestamp': dt_to_ts(START), 'key': key}, rule)
    body = ea.writeback_es.index.call_args[1]['body']
    assert 'aggregation_key' not in body
    assert body['aggregation_key_v2'] == 'k:' + key
    query = ea.writeback_es.search.call_args[1]['body']['query']['bool']['filter']['bool']['must'][-1]['bool']
    assert query['minimum_should_match'] == 1
    assert query['should'] == [{'term': {'aggregation_key_v2': 'k:' + key}},
                               {'match': {'aggregation_key': {'query': key, 'lenient': True}}}]


@pytest.mark.parametrize('field,value', [('aggregation_key', '123'), ('aggregation_key_v2', 'k:123')])
def test_restart_reuses_pending_group_without_forgetting_other_keys(ea, field, value):
    rule = ea.rules[0]
    rule.update(aggregation_key='key', aggregation=dt.timedelta(minutes=1), current_aggregate_id={'other': 'previous'},
                aggregate_alert_time={})
    pending = {'_id': 'existing', '_source': {field: value, 'alert_time': dt_to_ts(START + dt.timedelta(minutes=1))}}
    ea.writeback_es.search.return_value = {'hits': {'hits': [pending]}}
    ea.add_aggregated_alert({'@timestamp': dt_to_ts(START), 'key': 123}, rule)
    assert ea.writeback_es.index.call_args[1]['body']['aggregate_id'] == 'existing'
    assert rule['current_aggregate_id'] == {'other': 'previous', '123': 'existing'}
