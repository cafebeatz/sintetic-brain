from app.brain.ecosystem import CellEcosystem, SharedStudy
from app.services.memory_store import CollectiveMemory


def test_shared_memory_survives_ecosystem_restart(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'collective.db'}"
    first = CellEcosystem(seed_cells=["market"], memory=CollectiveMemory(db_url))
    first.share(SharedStudy(topic="water recycling", finding="Evidence one", source="source-a",
                            confidence=0.8, parent_cell="fundamental"))
    created = first.share(SharedStudy(topic="water recycling", finding="Evidence two", source="source-b",
                                      confidence=0.9, parent_cell="macro"))
    assert created is not None

    restarted = CellEcosystem(memory=CollectiveMemory(db_url))
    state = restarted.snapshot()
    assert state["storage"] == "persistent_sqlite_collective_memory"
    assert state["study_count"] == 2
    assert any(c["cell_id"] == "water-recycling" for c in state["cells"])


def test_same_source_does_not_trigger_reproduction(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'collective.db'}"
    ecosystem = CellEcosystem(memory=CollectiveMemory(db_url))
    for confidence in (0.8, 0.95):
        created = ecosystem.share(SharedStudy(topic="ai cooling", finding="Repeated source", source="same-source",
            confidence=confidence, parent_cell="market"))
    assert created is None
    assert not any(c["cell_id"] == "ai-cooling" for c in ecosystem.snapshot()["cells"])


def test_different_sources_create_specialist(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'collective.db'}"
    ecosystem = CellEcosystem(memory=CollectiveMemory(db_url))
    ecosystem.share(SharedStudy(topic="semiconductor materials", finding="Study A", source="a",
                                confidence=0.7, parent_cell="fundamental"))
    created = ecosystem.share(SharedStudy(topic="semiconductor materials", finding="Study B", source="b",
                                          confidence=0.7, parent_cell="institutional"))
    assert created is not None
    assert set(created.parent_cells) == {"fundamental", "institutional"}
