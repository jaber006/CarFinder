"""Source adapter registry."""
from carfinder.sources.grays import GraysAdapter
from carfinder.sources.gumtree import GumtreeAdapter

SOURCES = {
    GraysAdapter.name: GraysAdapter,
    GumtreeAdapter.name: GumtreeAdapter,
}
