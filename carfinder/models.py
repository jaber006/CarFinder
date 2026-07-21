"""Dataclasses shared across the pipeline."""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Listing:
    source: str
    source_id: str
    url: str
    title: str
    price: Optional[float] = None
    price_type: str = "asking"  # asking | buy_now | auction_current
    description: str = ""
    make: Optional[str] = None
    model: Optional[str] = None
    variant_raw: Optional[str] = None
    variant_norm: Optional[str] = None
    year: Optional[int] = None
    km: Optional[int] = None
    state: Optional[str] = None
    suburb: Optional[str] = None
    seller_type: str = "unknown"  # private | dealer | auction | unknown
    auction_ends_at: Optional[int] = None  # unix timestamp
    risk_flags: list = field(default_factory=list)
    raw: dict = field(default_factory=dict)


@dataclass
class CompsResult:
    median: Optional[float]
    n: int
    iqr: Optional[float]
    widen_level: int  # 0 = exact bucket, higher = progressively widened
    confidence: float  # 0..1
    delta_pct: Optional[float] = None  # gross (price vs median)
    net_delta_pct: Optional[float] = None  # after transaction costs


@dataclass
class CostBreakdown:
    buy_price: float
    buyers_premium: float
    stamp_duty: float
    transfer_fee: float
    recon_reserve: float
    selling_costs: float

    @property
    def total_cost(self) -> float:
        return (
            self.buy_price
            + self.buyers_premium
            + self.stamp_duty
            + self.transfer_fee
            + self.recon_reserve
            + self.selling_costs
        )


@dataclass
class DealScore:
    listing_id: int
    score: float
    tier: str
    components: dict
    comps: CompsResult
    costs: Optional[CostBreakdown]
    net_profit_estimate: Optional[float]
    watch_only: bool = False  # low confidence: accumulate comps, don't act
