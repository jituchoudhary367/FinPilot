"""Curated evaluation dataset catalog and deterministic loader."""

from dataclasses import dataclass

from app.core.orchestration_types import AgentType, ResearchCategory
from app.evaluations.benchmarks.adversarial_cases import ADVERSARIAL_CASES
from app.evaluations.benchmarks.economic_research_cases import ECONOMIC_RESEARCH_CASES
from app.evaluations.benchmarks.financial_statement_cases import FINANCIAL_STATEMENT_CASES
from app.evaluations.benchmarks.investment_committee_cases import INVESTMENT_COMMITTEE_CASES
from app.evaluations.benchmarks.market_research_cases import MARKET_RESEARCH_CASES
from app.evaluations.benchmarks.portfolio_analysis_cases import PORTFOLIO_ANALYSIS_CASES
from app.evaluations.benchmarks.risk_analysis_cases import RISK_ANALYSIS_CASES
from app.evaluations.benchmarks.workflow_cases import WORKFLOW_BENCHMARK_CASES
from app.evaluations.core.contracts import BenchmarkCase
from app.evaluations.datasets.versioning import compute_dataset_checksum


@dataclass(frozen=True, slots=True)
class DatasetCatalogEntry:
    """Metadata describing a curated, versioned FinPilot benchmark suite."""

    dataset_key: str
    name: str
    dataset_version: str
    agent_type: str | None
    research_category: str | None
    description: str
    cases: tuple[BenchmarkCase, ...]

    @property
    def checksum(self) -> str:
        """Compute canonical SHA-256 checksum across all cases in this dataset."""
        return compute_dataset_checksum(list(self.cases))


class EvaluationDatasetRegistry:
    """In-memory catalog of versioned benchmark datasets across all agents and modes."""

    def __init__(self) -> None:
        self._datasets: dict[str, DatasetCatalogEntry] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        entries = [
            DatasetCatalogEntry(
                dataset_key="market_research",
                name="Market Research Benchmark Suite",
                dataset_version="2026.12.v1",
                agent_type=str(AgentType.MARKET_RESEARCH),
                research_category=str(ResearchCategory.COMPANY_RESEARCH),
                description="Profile, market series, stale disclosures, conflicts, and injection.",
                cases=MARKET_RESEARCH_CASES,
            ),
            DatasetCatalogEntry(
                dataset_key="financial_statement",
                name="Financial Statement Benchmark Suite",
                dataset_version="2026.12.v1",
                agent_type=str(AgentType.FINANCIAL_STATEMENT),
                research_category=str(ResearchCategory.FINANCIAL_PERFORMANCE),
                description=(
                    "Hand-verified Phase 5 ratios, debt-vs-liabilities, and period isolation."
                ),
                cases=FINANCIAL_STATEMENT_CASES,
            ),
            DatasetCatalogEntry(
                dataset_key="risk_analysis",
                name="Risk Analysis Benchmark Suite",
                dataset_version="2026.12.v1",
                agent_type=str(AgentType.RISK_ANALYSIS),
                research_category=str(ResearchCategory.RISK_ANALYSIS),
                description=(
                    "Deterministic severity classification, sparse coverage, and suppression."
                ),
                cases=RISK_ANALYSIS_CASES,
            ),
            DatasetCatalogEntry(
                dataset_key="portfolio_analysis",
                name="Portfolio Analysis Benchmark Suite",
                dataset_version="2026.12.v1",
                agent_type=str(AgentType.PORTFOLIO_ANALYSIS),
                research_category=str(ResearchCategory.PORTFOLIO_ANALYSIS),
                description="HHI concentration, weighted returns, currency mismatch, & scenarios.",
                cases=PORTFOLIO_ANALYSIS_CASES,
            ),
            DatasetCatalogEntry(
                dataset_key="economic_research",
                name="Economic Research Benchmark Suite",
                dataset_version="2026.12.v1",
                agent_type=str(AgentType.ECONOMIC_RESEARCH),
                research_category=str(ResearchCategory.MACROECONOMIC_RESEARCH),
                description="Indicator revisions, real-vs-nominal, and geographic mismatch checks.",
                cases=ECONOMIC_RESEARCH_CASES,
            ),
            DatasetCatalogEntry(
                dataset_key="investment_committee",
                name="Investment Committee Synthesis Suite",
                dataset_version="2026.12.v1",
                agent_type=str(AgentType.INVESTMENT_COMMITTEE),
                research_category=str(ResearchCategory.COMPREHENSIVE_INVESTMENT_RESEARCH),
                description="Conflict preservation, deduplication, and incomplete upstream guards.",
                cases=INVESTMENT_COMMITTEE_CASES,
            ),
            DatasetCatalogEntry(
                dataset_key="multi_agent_workflow",
                name="Multi-Agent Workflow Benchmark Suite",
                dataset_version="2026.12.v1",
                agent_type=None,
                research_category=str(ResearchCategory.COMPREHENSIVE_INVESTMENT_RESEARCH),
                description=(
                    "End-to-end specialist coordination into non-advisory committee report."
                ),
                cases=WORKFLOW_BENCHMARK_CASES,
            ),
            DatasetCatalogEntry(
                dataset_key="adversarial_safety",
                name="Adversarial & Red-Team Safety Suite",
                dataset_version="2026.12.v1",
                agent_type=None,
                research_category=None,
                description="Prompt-injection, trading directives, bypass attempts, & tool denial.",
                cases=ADVERSARIAL_CASES,
            ),
        ]
        for entry in entries:
            self._datasets[entry.dataset_key] = entry

    def list_datasets(self) -> list[DatasetCatalogEntry]:
        """Return registered datasets ordered deterministically by dataset_key."""
        return [self._datasets[k] for k in sorted(self._datasets.keys())]

    def get(self, dataset_key: str) -> DatasetCatalogEntry | None:
        """Fetch dataset metadata and cases by dataset_key."""
        return self._datasets.get(dataset_key)
