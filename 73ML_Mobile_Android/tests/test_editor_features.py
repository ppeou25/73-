import copy
import os
import sys
import tempfile
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import mobile_core as core


def _new_save():
    template = core.SaveModel().load_data(core._template_data_from_embedded())
    teams, _players = core._world_catalog_from_model(template)
    team = next((item for item in teams if item["doc"] == "iml_world_v1"), teams[0])
    return core.build_new_save_model({
        "team_id": team["id"],
        "team_doc_name": team["doc"],
        "league_id": team["league_id"],
        "manager_name": "Feature Regression",
        "season": 1,
        "date": "2026-07-01",
        "budget_million": 100,
        "wallet_eur": 1_000_000,
        "manager_rating": 70,
        "selected_world_players": [],
        "include_default_roster": True,
        "custom_players": [],
    })


def test_player_editors_batch_skills_positions_ratings_and_undo():
    model = _new_save()
    assert len(model.players()) >= 11
    player_index = model.players()[0]["index"]
    before = copy.deepcopy(model.players()[0]["data"])
    before_parameters = list(before["parameters"])

    def edit():
        return (
            model.max_player_attributes(player_indexes=[player_index], target=127)
            + model.max_player_ratings(player_indexes=[player_index], overall=99, ca=200, pa=200)
            + model.max_player_positions(player_indexes=[player_index], target=2)
            + model.level_to_current_cap(player_indexes=[player_index])
            + model.edit_player_skills([player_index], ["android-regression-skill"], add=True)
            + model.set_additional_skill_ids([player_index], [101, 202])
        )

    changed = model.apply("mobile editor regression", edit)
    assert changed > 0
    edited = model.players()[0]["data"]
    assert all(edited["parameters"][i] == 127 for i in core.STAT_INDEXES)
    assert all(edited["parameters"][i] == 2 for i in range(1, 14))
    assert edited["_overall"] == 99
    assert edited["_iml_ca"]["ca"] == 200
    assert edited["_iml_ca"]["pa"] == 200
    assert "android-regression-skill" in edited["_skills"]
    assert edited["additional_skill_id"] == [101, 202]

    assert model.undo() == "mobile editor regression"
    restored = model.players()[0]["data"]
    assert restored["parameters"] == before_parameters
    assert restored.get("_overall") == before.get("_overall")
    assert restored.get("_iml_ca") == before.get("_iml_ca")
    assert restored.get("_skills") == before.get("_skills")
    assert restored.get("additional_skill_id") == before.get("additional_skill_id")


def test_finance_season_coaches_advanced_and_save_reload():
    model = _new_save()
    manager = model.manager()
    assert isinstance(manager, dict)
    assert model.coaches()
    assert model.squads()

    def edit():
        count = model.set_team_finance(
            transfer_funds_eur=123_000_000,
            wage_alloc_eur=2_500_000,
            wallet_eur=987_654,
        )
        count += model.set_season_points(88, rank=1, won=27, drawn=7, lost=4)
        count += model.set_season_honors(
            rank=1, points=88, won=27, drawn=7, lost=4, gf=81, ga=22,
            champion=True, champion_name="Regression FC",
            trophies=["联赛冠军", "杯赛冠军"], top4=True,
        )
        count += model.max_manager_attributes(90)
        count += model.max_coach_tactics(all_cards=True, target=99)
        count += model.set_path("summary.points", 89)
        return count

    assert model.apply("mobile feature regression", edit) > 0
    assert model.finance_doc()["budget"] == 123
    assert model.finance_doc()["wage_alloc"] == 2500
    assert model.manager()["wallet"]["balance_eur"] == 987_654
    assert model.summary["points"] == 89
    assert model.honor_record()["trophy"] == "联赛冠军、杯赛冠军"
    assert all(model.manager()["attributes"][key] == 90
               for key in ("coaching", "negotiation", "youth", "management"))

    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "features.imlsave")
        model.save(path)
        loaded = core.SaveModel().load(path)
        assert loaded.summary["points"] == 89
        assert loaded.finance_doc()["budget"] == 123
        assert loaded.finance_doc()["wage_alloc"] == 2500
        assert loaded.manager()["wallet"]["balance_eur"] == 987_654
        assert loaded.honor_record()["trophy"] == "联赛冠军、杯赛冠军"
        assert len(loaded.coaches()) == len(model.coaches())
        assert loaded.validate_structure(loaded.data)


def test_signing_updates_player_card_roster_and_real_transfer_funds():
    model = _new_save()
    pool = model.transfer_pool()
    assert pool, "embedded world player pool should not be empty"
    candidate = pool[0]
    squad_index = model.signing_squad_index()
    assert squad_index is not None
    players_before = len(model.players())
    roster_before = len(model.squads()[squad_index][1]["squad_data"]["player_list"])
    finance = model.finance_doc(create=True)
    funds_before = float(finance["budget"])

    signed = model.apply(
        "mobile signing regression",
        lambda: len(model.sign_players(
            [candidate], mode="max", years=3, fee_million=0.5,
            squad_index=squad_index, skills_mode="all",
        )),
    )
    assert signed == 1
    assert len(model.players()) == players_before + 1
    assert len(model.squads()[squad_index][1]["squad_data"]["player_list"]) == roster_before + 1
    assert abs(float(model.finance_doc()["budget"]) - (funds_before - 0.5)) < 1e-7
    assert model.validate_structure(model.data)


def test_saf_import_export_round_trip_with_generated_imlsave(tmp_path):
    model = _new_save()
    source = tmp_path / "source.imlsave"
    model.save(source)
    original_bytes = source.read_bytes()
    assert original_bytes[:2] == b"\x1f\x8b"

    # This workflow mirrors SAF import: content URI -> local cache -> SaveModel.
    import android_storage

    class InputStream:
        def __init__(self, data):
            self.data, self.offset, self.closed = data, 0, False
        def read(self, buffer):
            if self.offset >= len(self.data):
                return -1
            count = min(len(buffer), len(self.data) - self.offset)
            for i, value in enumerate(self.data[self.offset:self.offset + count]):
                buffer[i] = value if value < 128 else value - 256
            self.offset += count
            return count
        def close(self):
            self.closed = True

    class OutputStream:
        def __init__(self):
            self.data = bytearray()
            self.closed = False
        def write(self, values, offset, count):
            self.data.extend(int(values[offset + i]) & 255 for i in range(count))
        def flush(self):
            pass
        def close(self):
            self.closed = True

    class Resolver:
        def __init__(self, raw=b""):
            self.input = InputStream(raw)
            self.output = OutputStream()
        def openInputStream(self, _uri):
            return self.input
        def openOutputStream(self, _uri):
            return self.output

    def jarray(java_type):
        assert java_type == "b"
        return lambda values: list(values)

    resolver = Resolver(original_bytes)
    imported_bytes = android_storage.read_uri_bytes(resolver, "content://test/input", jarray)
    imported_path = tmp_path / "imported.imlsave"
    android_storage.atomic_write_bytes(imported_path, imported_bytes)
    imported = core.SaveModel().load(imported_path)
    assert len(imported.players()) == len(model.players())

    imported.apply(
        "SAF round-trip wallet edit",
        lambda: imported.set_team_finance(wallet_eur=7654321),
    )
    exported_path = tmp_path / "exported.imlsave"
    imported.save(exported_path)
    export_bytes = exported_path.read_bytes()

    export_resolver = Resolver()
    written = android_storage.write_uri_bytes(
        export_resolver, "content://test/output", export_bytes, jarray
    )
    assert written == len(export_bytes)
    returned_path = tmp_path / "returned.imlsave"
    android_storage.atomic_write_bytes(returned_path, bytes(export_resolver.output.data))
    returned = core.SaveModel().load(returned_path)
    assert returned.manager()["wallet"]["balance_eur"] == 7_654_321
    assert len(returned.players()) == len(imported.players())
    assert returned.validate_structure(returned.data)
