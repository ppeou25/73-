import os, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
import mobile_core as core


def _catalog():
    m = core.SaveModel().load_data(core._template_data_from_embedded())
    return m, *core._world_catalog_from_model(m)


def test_template_catalog():
    m, teams, players = _catalog()
    assert len(teams) == 180
    assert len(players) == 6109
    assert len(m._world_docs()) == 9


def test_create_and_reload():
    _, teams, _ = _catalog()
    t = teams[0]
    created = core.build_new_save_model({
        'team_id': t['id'], 'team_doc_name': t['doc'], 'league_id': t['league_id'],
        'manager_name': 'Android Test', 'season': 1, 'date': '2026-07-01',
        'budget_million': 100, 'wallet_eur': 1000000, 'manager_rating': 70,
        'selected_world_players': [], 'include_default_roster': True, 'custom_players': []
    })
    assert len(created.players()) >= 11
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'android_test.imlsave')
        created.save(p)
        loaded = core.SaveModel().load(p)
        assert len(loaded.players()) == len(loaded.squads()[0][1]['squad_data']['player_list'])


def test_99_world_players_ability_and_reload():
    _, teams, players = _catalog()
    selected = []
    for player in players[:99]:
        item = dict(player)
        item.update({'ovr': 88, 'ca': 177, 'pa': 199,
                     'attributes': {str(i): 123 for i in core.STAT_INDEXES},
                     'position_levels': [2] * len(core.POSITIONS)})
        selected.append(item)
    team = next(t for t in teams if t['doc'] == 'iml_world_v1')
    created = core.build_new_save_model({
        'team_id': team['id'], 'team_doc_name': team['doc'], 'league_id': team['league_id'],
        'manager_name': 'Mobile 99 Test', 'season': 1, 'date': '2026-07-01',
        'budget_million': 100, 'wallet_eur': 1000000, 'manager_rating': 90,
        'selected_world_players': selected, 'include_default_roster': False, 'custom_players': []
    })
    assert len(created.players()) == 99
    for player in created.players():
        data = player['data']
        assert (data['_overall'], data['_iml_ca']['ca'], data['_iml_ca']['pa']) == (88, 177, 199)
        assert all(data['parameters'][i] == 123 for i in core.STAT_INDEXES)
        assert all(data['parameters'][i] == 2 for i in range(1, 14))
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'android_99.imlsave')
        created.save(p)
        loaded = core.SaveModel().load(p)
        assert len(loaded.players()) == 99
        assert len(loaded.squads()[0][1]['squad_data']['player_list']) == 99

def test_android_saf_uses_java_activity_and_dispatches_callbacks():
    source_path = os.path.join(ROOT, "main.py")
    with open(source_path, "r", encoding="utf-8") as source_file:
        source = source_file.read()
    storage_path = os.path.join(ROOT, "android_storage.py")
    with open(storage_path, "r", encoding="utf-8") as storage_file:
        storage = storage_file.read()
    # startActivityForResult is a Java Activity method, not an android.activity module API.
    assert "activity_obj.startActivityForResult(intent, request_code)" in source
    assert "activity.startActivityForResult(" not in source
    assert "Clock.schedule_once(" in source
    assert "android_storage.read_uri_bytes" in source
    assert "android_storage.write_uri_bytes" in source
    assert "resolver.openInputStream(uri)" in storage
    assert "resolver.openOutputStream(uri)" in storage
